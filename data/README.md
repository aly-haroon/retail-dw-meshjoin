# Data

The data files aren't in the repository. Download `Online Retail.xlsx` from the
[UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/352/online+retail)
and put it in this folder.

The program writes three CSV files here each time it starts:

| File | Content |
|---|---|
| `online_sales_stream.csv` | online transactions in time order, read by the stream thread |
| `customer_master_data.csv` | generated customer attributes |
| `product_master_data.csv` | product names, plus generated categories and suppliers |

Source: Chen, D., Sain, S. L., and Guo, K. *Online Retail*. UCI Machine Learning Repository.
