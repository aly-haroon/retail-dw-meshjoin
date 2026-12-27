# sizes
PARTITION_SIZE = 500
CHUNK_SIZE = 500
STREAM_BUFFER_LIMIT = 1000

# speeds
PEAK_TPS = 80
NON_PEAK_TPS = 10
HOUR_SECONDS = 60  # 1 hour = 60 sec
PERIODIC_GROUPS = 48

# stores
STORE_LIST = {
    1: ("Online", "Web"),
    2: ("London Bridge", "London"),
    3: ("Manchester Arndale", "Manchester"),
    4: ("Birmingham Bullring", "Birmingham"),
    5: ("Edinburgh Princes", "Edinburgh"),
}

# value lists
GENDERS = ["Male", "Female"]
AGE_GROUPS = ["0-17", "18-25", "26-35", "36-45", "46-50", "51-55", "55+"]
OCCUPATIONS = ["Student", "Engineer", "Teacher", "Executive", "Clerk",
               "Healthcare", "Retail", "Homemaker", "Artist", "Other"]
CITY_CATEGORIES = ["A", "B", "C"]
STAY_YEARS = ["0", "1", "2", "3", "4+"]
MARITAL_STATUS = ["Single", "Married"]
PRODUCT_CATEGORIES = ["Home Decor", "Kitchen", "Stationery", "Toys",
                      "Seasonal Gifts", "Bags", "Jewelry", "Garden",
                      "Party", "Other"]
SUPPLIERS = [("SUP01", "Northwind Supplies"),
             ("SUP02", "Atlantic Gifts Ltd"),
             ("SUP03", "Midlands Wholesale"),
             ("SUP04", "Celtic Craft Co"),
             ("SUP05", "EuroPack Partners")]
