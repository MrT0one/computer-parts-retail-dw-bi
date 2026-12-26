#!/usr/bin/env python3
import os
import shutil
import subprocess
import sys

REQUIRED = (
    "olist_orders_dataset.csv",
    "olist_order_items_dataset.csv",
    "olist_products_dataset.csv",
    "olist_customers_dataset.csv",
    "olist_sellers_dataset.csv",
    "olist_order_payments_dataset.csv",
)

def _load_dotenv(root):
    p = os.path.join(root, ".env")
    if os.path.exists(p):
        for line in open(p, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    _load_dotenv(root)
    dst = os.path.join(root, "data", "olist")
    os.makedirs(dst, exist_ok=True)
    if any(not os.path.exists(os.path.join(dst, f)) for f in REQUIRED):
        import kagglehub
        src = kagglehub.dataset_download("olistbr/brazilian-ecommerce")
        for name in REQUIRED:
            p = os.path.join(src, name)
            if os.path.exists(p):
                shutil.copy2(p, os.path.join(dst, name))
    subprocess.run([sys.executable, os.path.join(root, "scripts", "import_olist_to_dw.py")], check=True)
    subprocess.run([sys.executable, os.path.join(root, "scripts", "load_olist_to_oltp_dw.py")], check=True)

if __name__ == "__main__":
    main()
