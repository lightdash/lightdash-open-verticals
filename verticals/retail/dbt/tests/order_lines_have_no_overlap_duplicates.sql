-- 1 to 9 December 2010 is in both of the publisher's sheets, 22,523 rows in each. The table must hold those days
-- once: as many lines as the second sheet has in raw, not twice that. A row here means the overlap was counted
-- twice or dropped.
with raw as (
    select count(*) as line_count
    from {{ source('raw', 'uci_invoice_lines') }}
    where sheet = 'Year 2010-2011' and date(invoice_date) between date '2010-12-01' and date '2010-12-09'
),

built as (
    select count(*) as line_count
    from {{ ref('fct_order_lines') }}
    where invoice_date between date '2010-12-01' and date '2010-12-09'
)

select raw.line_count as raw_lines, built.line_count as built_lines
from raw cross join built
where raw.line_count != built.line_count or built.line_count = 0
