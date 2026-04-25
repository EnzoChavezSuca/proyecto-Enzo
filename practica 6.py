import pandas as pd
from sqlalchemy import create_engine
#from extract import extract_data
#from transform import *
#from load import load_to_db

def clean_data(catalog, web, products):

    catalog["DATE"] = catalog["DATE"].astype(str).str.strip()
    web["DATE"] = web["DATE"].astype(str).str.strip()

    # --- LIMPIAR FECHAS ---
    catalog["DATE"] = pd.to_datetime(
        catalog["DATE"].astype(str).str.strip(),
        errors="coerce",
        dayfirst=True
    )

    web["DATE"] = pd.to_datetime(
        web["DATE"].astype(str).str.strip(),
        errors="coerce",
        dayfirst=True
    )

    # eliminar fechas inválidas
    catalog = catalog.dropna(subset=["DATE"])
    web = web.dropna(subset=["DATE"])

    # --- LIMPIAR CATALOG ---
    catalog["CATALOG"] = catalog["CATALOG"].str.strip().str.lower()
    web["CATALOG"] = web["CATALOG"].str.strip().str.lower()

    # normalizar valores
    catalog["CATALOG"] = catalog["CATALOG"].replace({"pet": "pets"})
    web["CATALOG"] = web["CATALOG"].replace({"pet": "pets"})

    # --- TIPOS NUMÉRICOS ---
    catalog["QTY"] = pd.to_numeric(catalog["QTY"], errors="coerce")
    web["QTY"] = pd.to_numeric(web["QTY"], errors="coerce")

    return catalog, web, products



dfCO = pd.read_csv("Catalog_Orders.csv", sep=";")
dfCO['QTY'] = pd.to_numeric(dfCO['QTY'], errors='coerce')
print(dfCO.head())  # muestra las primeras filas


dfWO = pd.read_csv("Web_orders.csv", sep=";")
print(dfWO.head())  # muestra las primeras filas

dfP = pd.read_csv("products.txt")
print(dfP.head())  # muestra las primeras filas


print(dfCO.info())
print(dfWO.info())
print(dfP.info())

print(dfCO['QTY'].describe())
print(dfWO['QTY'].describe())
print(dfP[['PRICE', 'COST']].describe())

print(dfCO.nunique())
print(dfWO.nunique())
print(dfP.nunique())

print("==============================================")
print("==============================================")

print(dfCO["CATALOG"].value_counts())
print("===================")
print(dfWO["CATALOG"].value_counts())


print("==============================================")
print("==============================================")

print(dfP[["PRICE","COST"]].corr())

print("==============================================")
print("==============================================")


dfCO["source"] = "Catalog"
dfWO["source"] = "Web"

all_orders = pd.concat([dfCO, dfWO])
print(all_orders["source"].value_counts())

print("==============================================")
print("==============================================")

print(all_orders.groupby("CATALOG")["QTY"].sum())

print("==============================================")
print("==============================================")

print(all_orders["custnum"].value_counts().head())

print("==============================================")
print("==============================================")

print(dfCO["PCODE"].str.extract(r"([A-Z]{2})"))

print("==============================================")
print("==============================================")

for name, df in [("Catalog", dfCO), ("Web", dfWO), ("Products", dfP)]:
    print(f"\n--- {name} ---")
    print("Valores nulos:\n", df.isnull().sum())
    print("Duplicados:", df.duplicated().sum())


print("==============================================")
print("==============================================")

print(dfCO["QTY"].describe())
print(dfP["PRICE"].describe())

print("==============================================")
print("==============================================")

dfCO["CATALOG_clean"] = dfCO["CATALOG"].str.strip().str.lower()
dfWO["CATALOG_clean"] = dfWO["CATALOG"].str.strip().str.lower()

print(dfCO["CATALOG_clean"].value_counts())
print(dfWO["CATALOG_clean"].value_counts())

print("==============================================")
print("==============================================")

print(dfCO[dfCO["CATALOG_clean"] != dfCO["CATALOG_clean"].mode()[0]])

dfCO = dfCO.drop(['CATALOG_clean', 'source'], axis=1)
dfWO = dfWO.drop(['CATALOG_clean', 'source'], axis=1)

dfCO, dfWO, dfP = clean_data(dfCO, dfWO, dfP)

print(dfCO.head())  # muestra las primeras filas
print(dfWO.head())  # muestra las primeras filas
print(dfP.head())  # muestra las primeras filas


def create_fact_table(catalog, web):

    catalog["store_canal"] = "catalog"
    web["store_canal"] = "web"

    orders = pd.concat([catalog, web])

    return orders

def integrate_products(orders, products):
    df = orders.merge(products, on="PCODE", how="left")

    # métricas
    df["sales_amount"] = df["QTY"] * df["PRICE"]
    df["cost_amount"] = df["QTY"] * df["COST"]
    df["profit"] = df["sales_amount"] - df["cost_amount"]

    return df

def create_dimensions(df):

    # DIM DATE
    dim_date = df[["DATE"]].drop_duplicates().copy()
    dim_date["date_id"] = dim_date.index + 1
    dim_date["day"] = dim_date["DATE"].dt.day
    dim_date["month"] = dim_date["DATE"].dt.month
    dim_date["year"] = dim_date["DATE"].dt.year

    # DIM PRODUCT
    dim_product = df[["PCODE","DESCRIP","CATALOG","PRICE","COST"]].drop_duplicates()
    dim_product = dim_product.rename(columns={
        "PCODE":"product_id",
        "DESCRIP":"product_name",
        "CATALOG":"category"
    })

    # DIM CUSTOMER
    dim_customer = df[["custnum"]].drop_duplicates()
    dim_customer["customer_id"] = dim_customer.index + 1
    dim_customer = dim_customer.rename(columns={"custnum":"name"})

    # DIM STORE
    dim_store = df[["store_canal"]].drop_duplicates()
    dim_store["store_id"] = dim_store.index + 1

    return dim_date, dim_product, dim_customer, dim_store

def create_fact(df, dim_date, dim_customer, dim_store):

    df = df.merge(dim_date, on="DATE")
    df = df.merge(dim_customer, left_on="custnum", right_on="name")
    df = df.merge(dim_store, on="store_canal")

    fact = df[[
        "date_id","PCODE","customer_id","store_id",
        "QTY","sales_amount","cost_amount","profit"
    ]].copy()

    fact = fact.rename(columns={
        "PCODE":"product_id",
        "QTY":"quantity"
    })

    return fact


def load_to_db(dim_date, dim_product, dim_customer, dim_store, fact):

    engine = create_engine(
        "postgresql+psycopg2://postgres:root@localhost:5432/empresa"
    )

    dim_product = dim_product.drop_duplicates(subset=["product_id"])

    dim_date.to_sql("dim_date", engine, if_exists="append", index=False)
    dim_product.to_sql("dim_product", engine, if_exists="append", index=False)
    dim_customer.to_sql("dim_customer", engine, if_exists="append", index=False)
    dim_store.to_sql("dim_store", engine, if_exists="append", index=False)
    fact.to_sql("fact_sales", engine, if_exists="append", index=False)

    print("Datos cargados correctamente")

orders = create_fact_table(dfCO, dfWO)
df = integrate_products(orders, dfP)
dim_date, dim_product, dim_customer, dim_store = create_dimensions(df)
fact = create_fact(df, dim_date, dim_customer, dim_store)

load_to_db(dim_date, dim_product, dim_customer, dim_store, fact)

