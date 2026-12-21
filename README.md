# Olist E-Commerce Business Analytics

**Aditya Kaushal** · Brazilian marketplace · 2016–2018

[Explore the Tableau dashboard](https://public.tableau.com/app/profile/aditya.kaushal/viz/Olist_ECommerce_Final/01ExecutiveOverview) · [Read the one-page business report](reports/olist_business_insights.pdf) · [Browse the SQL analysis](sql/)

Merchandise sales more than doubled between January–August 2017 and the same months in 2018. Yet only **3 in 100 customers** with a delivered order made another purchase during the study period. I analysed 99,441 orders to identify where Olist could encourage a second purchase and which delivery problems deserved a closer look.

## Executive overview

[![Executive overview showing order volume, merchandise sales, delivery performance and product categories](dashboards/screenshots/01_executive_overview.png)](https://public.tableau.com/app/profile/aditya.kaushal/viz/Olist_ECommerce_Final/01ExecutiveOverview)

| Metric               |   Result | How to read it                                                     |
| -------------------- | -------: | ------------------------------------------------------------------ |
| Orders placed        |   99,441 | All order statuses                                                 |
| Delivered orders     |   96,478 | 97.02% of orders placed                                            |
| Merchandise sales    | R$13.22M | Delivered item value, excluding freight                            |
| Average order value  | R$137.04 | Merchandise sales per delivered order                              |
| Repeat purchase rate |    3.00% | 2,801 of 93,358 purchasing customers had multiple delivered orders |
| On-time delivery     |   93.23% | 89,936 of 96,470 deliveries with usable dates                      |

The figures above cover the full analysis period. Interactive filters can change dashboard values. Sales measure merchandise value in Brazilian reais and exclude freight, so they should not be interpreted as Olist’s profit.

## Findings and decisions

### Which customers should receive a second-purchase offer?

Of 90,557 one-time buyers, 35,206 fell into the high-value one-time segment. They generated about R$9.42M in merchandise sales. A first experiment would offer complementary products to a random sample of eligible buyers and compare their 60-day repeat purchase rate and margin per customer with a holdout group.

Customers who first purchased near the end of the dataset had less time to return. The 3% figure describes observed repeat purchases. For a fairer comparison, the cohort analysis groups customers by first purchase month and compares them at the same time since purchase.

<details>
<summary>View the customer retention dashboard</summary>

![Customer segments, sales by segment and monthly cohort retention](dashboards/screenshots/02_customer_retention.png)

</details>

### Where should the logistics team investigate delays?

São Paulo and Rio de Janeiro accounted for 3,315 of 6,534 late deliveries, or **50.7%**. These states are a starting point for investigating the largest number of delays. To identify the least reliable routes, compare late deliveries as a share of eligible deliveries on each route. High order volume alone can produce a large delay count.

<details>
<summary>View the delivery and logistics dashboard</summary>

![Delivery performance and geographic patterns in fulfilment](dashboards/screenshots/03_delivery_logistics.png)

</details>

### How closely did delivery timing track customer satisfaction?

On-time orders averaged **4.29 out of 5** compared with **2.27** for late orders. The 2.02-point gap is an association. Product mix and regional differences could also affect ratings. A practical test would compare proactive shipping updates with standard communication for orders at risk of delay, tracking review scores and complaint rates.

<details>
<summary>View the customer satisfaction dashboard</summary>

![Review score distribution and average ratings by delivery performance](dashboards/screenshots/04_customer_satisfaction.png)

</details>

## How the analysis works

| Stage               | Approach                                                                                                          | Project files                                                                                                          |
| ------------------- | ----------------------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------- |
| Inspect and clean   | Use Python and pandas to inspect missing values, duplicates and keys, then prepare Excel summaries with openpyxl. | [Python scripts 01–05](python/)                                                                                        |
| Load and validate   | Create PostgreSQL tables, import the cleaned data with psycopg and validate the loaded records.                   | [Schema](sql/01_create_tables.sql) · [Import](python/06_database_import.py) · [Validation](sql/02_data_validation.sql) |
| Analyse performance | Explore sales, order status and delivery trends in SQL and Python. Plot results with Matplotlib and Seaborn.      | [SQL queries](sql/) · [Exploratory analysis](python/07_exploratory_data_analysis.py)                                   |
| Segment customers   | Use recency, frequency and monetary value (RFM) to group customers. Measure returns by monthly cohort.            | [RFM](python/08_customer_rfm_analysis.py) · [Cohorts](python/09_cohort_retention_analysis.py)                          |
| Build dashboards    | Prepare six Tableau data sources and check their outputs against analytical totals.                               | [Tableau preparation](python/10_tableau_data_preparation.py) · [Dashboard previews](dashboards/screenshots/)           |

**Counting rules.** The overview counts 96,096 distinct customers across all order statuses. Retention uses the 93,358 customers with a delivered purchase. Eight delivered orders lack the dates needed to assess punctuality. For weighted cohort retention, each month includes only cohorts with enough follow-up time to reach that month.

## Running the analysis locally

To inspect the findings without setting up a database, start with the [reports](reports/) and dashboard previews. To rebuild the analysis, use a separate PostgreSQL database and a Python environment.

1. Download the [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce). Extract the CSVs locally. Check the input paths in the numbered scripts before running them.
2. From the repository root, create an isolated environment. The example below uses Python 3.11 on macOS or Linux.

   ```bash
   python3.11 -m venv .venv
   source .venv/bin/activate
   python -m pip install -r requirements.txt
   ```

3. Run Python scripts 01–05 in order. Review the cleaning and validation reports before importing the data.
4. Run `sql/01_create_tables.sql` in the project database. Check the connection settings in Python scripts 06–10 and supply the database password locally when prompted. Run Python script 06, then SQL files 02–05 in order.
5. Run Python scripts 07–10 to generate analysis outputs and Tableau inputs. Compare the unfiltered totals with the executive overview above.

The repository includes dashboard previews. Use the Tableau link above to explore the interactive workbook.
