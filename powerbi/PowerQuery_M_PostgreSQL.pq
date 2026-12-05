let
    Source = PostgreSQL.Database("localhost:5432", "retail_dw"),
    dw_fact_sales = Source{[Schema="dw", Item="fact_sales"]}[Data]
in
    dw_fact_sales

let
    Source = PostgreSQL.Database("localhost:5432", "retail_dw"),
    dw_dim_date = Source{[Schema="dw", Item="dim_date"]}[Data]
in
    dw_dim_date

let
    Source = PostgreSQL.Database("localhost:5432", "retail_dw"),
    dw_dim_product = Source{[Schema="dw", Item="dim_product"]}[Data]
in
    dw_dim_product

let
    Source = PostgreSQL.Database("localhost:5432", "retail_dw"),
    dw_dim_customer = Source{[Schema="dw", Item="dim_customer"]}[Data]
in
    dw_dim_customer

let
    Source = PostgreSQL.Database("localhost:5432", "retail_dw"),
    dw_dim_store = Source{[Schema="dw", Item="dim_store"]}[Data]
in
    dw_dim_store
