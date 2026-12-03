-- The publisher's two sheets both hold 1 to 9 December 2010. Those days are kept from the second sheet only,
-- so no invoice line is counted twice.
select
    concat(if(sheet = 'Year 2009-2010', 'a', 'b'), '-', cast(row_number as string)) as line_id,
    sheet,
    row_number,
    invoice,
    upper(trim(stock_code)) as stock_code,
    nullif(trim(regexp_replace(description, r'\s+', ' ')), '') as description,
    quantity,
    datetime(invoice_date) as invoice_at,
    price as unit_price_gbp,
    nullif(customer_id, '') as customer_id,
    country
from {{ source('raw', 'uci_invoice_lines') }}
where not (sheet = 'Year 2009-2010' and date(invoice_date) >= date '2010-12-01')
