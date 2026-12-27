-- working tables for the ETL (not part of the star schema)

DROP TABLE IF EXISTS shed_table;
DROP TABLE IF EXISTS periodic_sales_data;
DROP TABLE IF EXISTS customer_master_data;
DROP TABLE IF EXISTS product_master_data;

-- customer master data, md_row = 1..N for paging
CREATE TABLE customer_master_data (
    md_row                      INT          NOT NULL,
    customer_id                 INT          NOT NULL,
    gender                      VARCHAR(6)   NOT NULL,
    age_group                   VARCHAR(5)   NOT NULL,
    occupation                  VARCHAR(20)  NOT NULL,
    city_category               CHAR(1)      NOT NULL,
    stay_in_current_city_years  VARCHAR(2)   NOT NULL,
    marital_status              VARCHAR(7)   NOT NULL,
    PRIMARY KEY (md_row),
    UNIQUE KEY uq_cmd_customer (customer_id)
) ENGINE = InnoDB;

-- product master data
CREATE TABLE product_master_data (
    md_row            INT           NOT NULL,
    product_id        VARCHAR(20)   NOT NULL,
    product_name      VARCHAR(255)  NOT NULL,
    product_category  VARCHAR(20)   NOT NULL,
    supplier_id       VARCHAR(5)    NOT NULL,
    supplier_name     VARCHAR(40)   NOT NULL,
    PRIMARY KEY (md_row),
    UNIQUE KEY uq_pmd_product (product_id)
) ENGINE = InnoDB;

-- store sales, released one group per hour
CREATE TABLE periodic_sales_data (
    staging_id      INT            NOT NULL AUTO_INCREMENT,
    transaction_id  VARCHAR(10)    NOT NULL,
    customer_id     INT            NOT NULL,
    product_id      VARCHAR(20)    NOT NULL,
    quantity        INT            NOT NULL,
    unit_price      DECIMAL(10,3)  NOT NULL,
    event_time      DATETIME       NOT NULL,
    sales_mode      VARCHAR(8)     NOT NULL,
    release_hour    TINYINT        NOT NULL,
    released        TINYINT(1)     NOT NULL DEFAULT 0,
    PRIMARY KEY (staging_id),
    KEY idx_release (release_hour, released)
) ENGINE = InnoDB;

-- shed transactions (peak), read back in non-peak
CREATE TABLE shed_table (
    shed_id         BIGINT         NOT NULL AUTO_INCREMENT,
    transaction_id  VARCHAR(10)    NOT NULL,
    customer_id     INT            NOT NULL,
    product_id      VARCHAR(20)    NOT NULL,
    quantity        INT            NOT NULL,
    unit_price      DECIMAL(10,3)  NOT NULL,
    event_time      DATETIME       NOT NULL,
    sales_mode      VARCHAR(8)     NOT NULL,
    shed_time       DATETIME(3)    NOT NULL,
    PRIMARY KEY (shed_id)
) ENGINE = InnoDB;
