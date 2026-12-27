-- star schema (MySQL 8)
-- run: mysql -u <user> -p retail_dw < sql/create_dw.sql

-- drop old schema first (view, fact, then dims)
DROP VIEW  IF EXISTS STORE_QUARTERLY_SALES;
DROP TABLE IF EXISTS fact_sales;
DROP TABLE IF EXISTS dim_customer;
DROP TABLE IF EXISTS dim_product;
DROP TABLE IF EXISTS dim_supplier;
DROP TABLE IF EXISTS dim_store;
DROP TABLE IF EXISTS dim_time;


-- customers
CREATE TABLE dim_customer (
    customer_key                INT          NOT NULL AUTO_INCREMENT,
    customer_id                 INT          NOT NULL,
    gender                      VARCHAR(6)   NOT NULL,
    age_group                   VARCHAR(5)   NOT NULL,
    occupation                  VARCHAR(20)  NOT NULL,
    city_category               CHAR(1)      NOT NULL,
    stay_in_current_city_years  VARCHAR(2)   NOT NULL,
    marital_status              VARCHAR(7)   NOT NULL,
    PRIMARY KEY (customer_key),
    UNIQUE KEY uq_customer_id (customer_id)
) ENGINE = InnoDB;

-- products
CREATE TABLE dim_product (
    product_key       INT           NOT NULL AUTO_INCREMENT,
    product_id        VARCHAR(20)   NOT NULL,
    product_name      VARCHAR(255)  NOT NULL,
    product_category  VARCHAR(20)   NOT NULL,
    PRIMARY KEY (product_key),
    UNIQUE KEY uq_product_id (product_id)
) ENGINE = InnoDB;

-- suppliers
CREATE TABLE dim_supplier (
    supplier_key   INT          NOT NULL AUTO_INCREMENT,
    supplier_id    VARCHAR(5)   NOT NULL,
    supplier_name  VARCHAR(40)  NOT NULL,
    PRIMARY KEY (supplier_key),
    UNIQUE KEY uq_supplier_id (supplier_id)
) ENGINE = InnoDB;

-- stores (1 = online, 2-5 = physical)
CREATE TABLE dim_store (
    store_key   INT          NOT NULL AUTO_INCREMENT,
    store_id    INT          NOT NULL,
    store_name  VARCHAR(40)  NOT NULL,
    city        VARCHAR(20)  NOT NULL,
    PRIMARY KEY (store_key),
    UNIQUE KEY uq_store_id (store_id)
) ENGINE = InnoDB;

-- time, one row per hour, key = YYYYMMDDHH
CREATE TABLE dim_time (
    time_key      INT          NOT NULL,
    full_date     DATE         NOT NULL,
    hour          TINYINT      NOT NULL,
    day_of_month  TINYINT      NOT NULL,
    month         TINYINT      NOT NULL,
    month_name    VARCHAR(9)   NOT NULL,
    quarter       TINYINT      NOT NULL,
    year          SMALLINT     NOT NULL,
    day_of_week   VARCHAR(9)   NOT NULL,
    day_type      VARCHAR(7)   NOT NULL,   -- Weekday / Weekend
    season        VARCHAR(6)   NOT NULL,   -- Winter = Dec-Feb, Spring = Mar-May etc.
    half_year     VARCHAR(2)   NOT NULL,   -- H1 / H2
    PRIMARY KEY (time_key)
) ENGINE = InnoDB;


-- fact: one row per product in a cart
CREATE TABLE fact_sales (
    sale_key         BIGINT         NOT NULL AUTO_INCREMENT,
    transaction_id   VARCHAR(10)    NOT NULL,
    customer_key     INT            NOT NULL,
    product_key      INT            NOT NULL,
    supplier_key     INT            NOT NULL,
    store_key        INT            NOT NULL,
    time_key         INT            NOT NULL,
    quantity         INT            NOT NULL,
    revenue          DECIMAL(14,3)  NOT NULL,   -- quantity x unit_price
    sales_mode       VARCHAR(8)     NOT NULL,   -- Online / Periodic
    processing_mode  VARCHAR(8)     NOT NULL,   -- Live / Hourly / Shed
    PRIMARY KEY (sale_key),
    KEY idx_fact_cart_product (transaction_id, product_key),
    CONSTRAINT fk_fact_customer FOREIGN KEY (customer_key) REFERENCES dim_customer (customer_key),
    CONSTRAINT fk_fact_product  FOREIGN KEY (product_key)  REFERENCES dim_product  (product_key),
    CONSTRAINT fk_fact_supplier FOREIGN KEY (supplier_key) REFERENCES dim_supplier (supplier_key),
    CONSTRAINT fk_fact_store    FOREIGN KEY (store_key)    REFERENCES dim_store    (store_key),
    CONSTRAINT fk_fact_time     FOREIGN KEY (time_key)     REFERENCES dim_time     (time_key)
) ENGINE = InnoDB;
