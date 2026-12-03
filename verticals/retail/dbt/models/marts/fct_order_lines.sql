-- One row per invoice line of the gift retailer, December 2009 to December 2011, with the flags the other
-- gift retailer tables are built from.
with lines as (
    select * from {{ ref('stg_uci_invoice_lines') }}
),

-- A sale entered and cancelled the same day, for the same customer, product, quantity and price, was a mistake
-- at the till, not trade. Two of them are bigger than any real day's sales. Both halves are flagged, so the
-- mistake counts neither as a sale nor as a cancellation.
keyed as (
    select
        *,
        starts_with(invoice, 'C') as is_cancellation,
        date(invoice_at) as invoice_date,
        to_json_string(struct(customer_id, stock_code, abs(quantity) as units, unit_price_gbp, date(invoice_at) as day)) as pair_key
    from lines
),

same_day_pairs as (
    select pair_key
    from keyed
    where customer_id is not null
    group by pair_key
    having countif(is_cancellation and quantity < 0) > 0 and countif(not is_cancellation and quantity > 0) > 0
),

flagged as (
    select
        keyed.* except (pair_key),
        -- Postage, fees, manual adjustments, samples, vouchers and test rows are not products.
        not regexp_contains(
            keyed.stock_code,
            r'^(POST|DOT|M|C2|C3|D|S|B|BANK CHARGES|AMAZONFEE|CRUK|ADJUST\d*|TEST\d*|GIFT_.*)$'
        ) and regexp_contains(keyed.invoice, r'^C?\d+$') as is_product,
        same_day_pairs.pair_key is not null as is_cancelled_same_day
    from keyed
    left join same_day_pairs using (pair_key)
)

select
    line_id,
    invoice,
    invoice_at,
    invoice_date,
    extract(year from invoice_date) as year,
    stock_code,
    description,
    quantity,
    unit_price_gbp,
    round(quantity * unit_price_gbp, 2) as line_value_gbp,
    customer_id,
    country,
    country = 'United Kingdom' as is_uk,
    is_cancellation,
    is_product,
    is_cancelled_same_day,
    is_product and not is_cancellation and not is_cancelled_same_day and quantity > 0 and unit_price_gbp > 0 as is_sale,
    is_product and is_cancellation and not is_cancelled_same_day and quantity < 0 and unit_price_gbp > 0
        as is_cancelled_product,
    {{ is_christmas_product('description') }} as is_christmas_product,
    date_diff(date(extract(year from invoice_date), 12, 25), invoice_date, day) as days_to_christmas
from flagged
