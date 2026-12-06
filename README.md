# NGTL Flow Monitor

An interactive monitor of Alberta's NGTL gas pipeline system (owned and operated by TC Energy): how full it is, why it changed, and how it relates to Alberta's gas price, U.S. storage and Henry Hub.

Open `index.html` through any static web server (for example `python3 -m http.server`), or publish the folder with GitHub Pages.

## Pages
1. Pipeline flows: utilization at East Gate, West Gate and Upstream of James River, plus why West Gate fell and why East Gate runs fuller
2. Storage and price: U.S. storage against the five-year range, Henry Hub trend and volatility, and a test of whether storage reports move price
3. Flows against price: Alberta's gas price against Henry Hub, and which key point moves the discount
4. January 2026: flows, price and storage through the price spike
5. Operations checks: capacity changes and data-quality checks
6. Method and limits

## Findings, including what did not hold
- West Gate utilization for January to September 2026 was 73.5%, against 85.3% a year earlier, on flat capacity.
- The drop shows up one-for-one in U.S. imports at Eastport, Idaho (−0.37 Bcf/d). B.C. gas into Washington at Sumas also fell, western power burn was lower and Pacific storage was fuller, which points to weaker demand in the U.S. West rather than a pipeline problem. The causes are labelled as hypotheses.
- East Gate runs fuller because its capacity grew 7% from 2017 to 2025 while its flow grew 22%; West Gate and James River capacity grew faster than their flows.
- Alberta gas averaged 66% below Henry Hub for January to September 2026. In months East Gate ran at or above capacity the discount averaged 58%; under 90% full, 31%. West Gate and James River show no steady link. Most of the link is between years, not month to month.
- Storage surprises against a five-year norm did not predict the daily Henry Hub move (hit rate about 50%).

## Limits
CER data is quarterly, so this is a history layer, not a live feed. The Alberta price is the monthly reference price (a netback a little below AECO), not daily AECO. Spot price is used, not futures. Weather, hydro, other CER pipelines and analyst consensus are not included and would be the next datasets to add.

## Rebuilding the data
`scripts/` holds the Python that turns the CER, EIA, Government of Alberta and Bank of Canada downloads into `data/*.json`. `data/alberta_reference_price.csv` is the Alberta reference price table used by `build_alberta.py`. The file paths inside the scripts are the ones used on the original machine; edit them to point at your downloads.

## Sources
Canada Energy Regulator, Pipeline Throughput and Capacity Data (NGTL system). U.S. Energy Information Administration, natural gas bulk data file. Government of Alberta, Alberta natural gas reference price. Bank of Canada, daily USD/CAD exchange rate. Contains information licensed under the Open Government Licence – Canada and the Open Government Licence – Alberta.

Analysis and charts by Ferzan Khan.
