#!/usr/bin/env python3
import csv
import datetime as dt
import os
import random
from collections import defaultdict

SEED = 20261122

TARGET_TOTAL_REVENUE = 25_423_149_700
TARGET_TOTAL_PROFIT = 3_302_899_700
TARGET_TOTAL_COST = TARGET_TOTAL_REVENUE - TARGET_TOTAL_PROFIT
TARGET_PAYMENT_TRAP_EXTRA = 27_223_548_400 - TARGET_TOTAL_REVENUE

CATEGORIES = [
    (1, "GPU", "GPU (Card đồ họa)", 0.112, 3_200_000, 11_500_000, 8.50, 0.112),
    (2, "CPU", "CPU (Bộ vi xử lý)", 0.100, 1_800_000, 6_500_000, 5.28, 0.100),
    (3, "MAIN", "Mainboard (Bo mạch chủ)", 0.134, 1_400_000, 4_500_000, 3.54, 0.134),
    (4, "SSD", "SSD (Ổ cứng thể rắn)", 0.143, 550_000, 2_400_000, 2.82, 0.143),
    (5, "RAM", "RAM (Bộ nhớ trong)", 0.151, 450_000, 1_800_000, 2.22, 0.151),
    (6, "PSU", "PSU (Nguồn máy tính)", 0.172, 650_000, 2_200_000, 1.41, 0.172),
    (7, "CASE", "Case (Vỏ máy tính)", 0.215, 550_000, 1_900_000, 1.05, 0.215),
    (8, "COOL", "Cooling (Tản nhiệt)", 0.237, 350_000, 1_600_000, 0.59, 0.237),
]

BRANDS = [
    (1, "ASUS"),
    (2, "MSI"),
    (3, "Gigabyte"),
    (4, "Intel"),
    (5, "AMD"),
    (6, "Kingston"),
    (7, "Samsung"),
    (8, "Corsair"),
    (9, "Cooler Master"),
    (10, "DeepCool"),
    (11, "NZXT"),
    (12, "Western Digital"),
]

CATEGORY_BRANDS = {
    1: [1, 2, 3],          
    2: [4, 5],             
    3: [1, 2, 3],          
    4: [6, 7, 12],         
    5: [6, 8],             
    6: [8, 9, 10],         
    7: [8, 9, 10, 11],     
    8: [9, 10, 11],        
}

STORES = [
    (1, "Cửa hàng Cầu Giấy", "Hà Nội", "Miền Bắc", "Offline"),
    (2, "Cửa hàng Đống Đa", "Hà Nội", "Miền Bắc", "Offline"),
    (3, "Kênh Online Website", "Hà Nội", "Miền Bắc", "Online"),
]

SEGMENTS = ["Gaming", "Văn phòng", "Kỹ thuật viên", "DN nhỏ"]
SEGMENT_WEIGHTS = [0.38, 0.27, 0.20, 0.15]

CITIES = [
    ("Hà Nội", "Miền Bắc", 0.68),
    ("Hải Phòng", "Miền Bắc", 0.08),
    ("Bắc Ninh", "Miền Bắc", 0.07),
    ("Đà Nẵng", "Miền Trung", 0.06),
    ("TP. Hồ Chí Minh", "Miền Nam", 0.11),
]
MONTH_WEIGHTS = [
    0.88, 0.82, 0.85, 0.94, 1.03, 0.97, 0.94, 1.32, 1.04, 0.85, 1.12, 1.18,
    0.94, 0.98, 1.08, 0.97, 1.07, 1.04, 1.18, 1.31, 1.03, 1.07, 1.24, 1.46,
]


def round_to_100(val: float) -> int:
    return int(round(val / 100.0)) * 100


def generate_all(output_dir: str) -> dict:
    rng = random.Random(SEED)
    os.makedirs(output_dir, exist_ok=True)
    categories_rows = [
        {
            "category_id": c[0],
            "category_code": c[1],
            "category_name": c[2],
            "target_margin": c[3],
        }
        for c in CATEGORIES
    ]
    brands_rows = [{"brand_id": b[0], "brand_name": b[1]} for b in BRANDS]
    stores_rows = [
        {
            "store_id": s[0],
            "store_name": s[1],
            "city": s[2],
            "region": s[3],
            "channel_type": s[4],
        }
        for s in STORES
    ]
    products_rows = []
    prod_by_cat = defaultdict(list)
    pid = 1
    brand_map = dict(BRANDS)
    for cat_id, code, cname, tmargin, pmin, pmax, _, _ in CATEGORIES:
        b_list = CATEGORY_BRANDS[cat_id]
        for idx in range(1, 21):
            bid = b_list[(idx - 1) % len(b_list)]
            frac = (idx - 0.5) / 20.0
            list_price = round_to_100(pmin + frac * (pmax - pmin) * rng.uniform(0.92, 1.08))
            list_price = max(pmin, min(pmax, list_price))
            std_cost = round_to_100(list_price * (1.0 - tmargin))
            sku = f"{code}-{idx:03d}"
            pname = f"{brand_map[bid]} {code} Series {idx:02d}"
            row = {
                "product_id": pid,
                "sku": sku,
                "product_name": pname,
                "category_id": cat_id,
                "brand_id": bid,
                "list_price": list_price,
                "standard_cost": std_cost,
            }
            products_rows.append(row)
            prod_by_cat[cat_id].append(row)
            pid += 1
    customers_rows = []
    start_reg = dt.date(2023, 1, 1)
    city_names = [c[0] for c in CITIES]
    city_weights = [c[2] for c in CITIES]
    city_region = {c[0]: c[1] for c in CITIES}
    for cid in range(1, 6201):
        seg = rng.choices(SEGMENTS, weights=SEGMENT_WEIGHTS, k=1)[0]
        city = rng.choices(city_names, weights=city_weights, k=1)[0]
        reg_date = start_reg + dt.timedelta(days=rng.randint(0, 1000))
        customers_rows.append({
            "customer_id": cid,
            "customer_code": f"CUS{cid:05d}",
            "segment": seg,
            "city": city,
            "region": city_region[city],
            "registered_date": reg_date.isoformat(),
        })
    completed_store_pool = [1] * 2035 + [3] * 1980 + [2] * 1508
    rng.shuffle(completed_store_pool)
    all_cids = list(range(1, 6201))
    rng.shuffle(all_cids)
    purchasing_cids = all_cids[:3445]
    repeat_cids = purchasing_cids[:1415]
    single_cids = purchasing_cids[1415:]
    completed_customer_pool = list(single_cids) + list(repeat_cids) * 2
    remaining_orders = 5523 - len(completed_customer_pool)
    for _ in range(remaining_orders):
        completed_customer_pool.append(rng.choice(repeat_cids))
    rng.shuffle(completed_customer_pool)
    non_comp_statuses = ["Cancelled"] * 298 + ["Returned"] * 179
    rng.shuffle(non_comp_statuses)
    month_starts = []
    for yr in (2024, 2025):
        for mo in range(1, 13):
            first = dt.date(yr, mo, 1)
            nxt = dt.date(yr + (mo // 12), (mo % 12) + 1, 1)
            days_in_m = (nxt - first).days
            month_starts.append((first, days_in_m))

    order_specs = []
    for i in range(5523):
        m_idx = rng.choices(range(24), weights=MONTH_WEIGHTS, k=1)[0]
        m_first, m_days = month_starts[m_idx]
        odate = m_first + dt.timedelta(days=rng.randint(0, m_days - 1))
        order_specs.append({
            "order_date": odate,
            "customer_id": completed_customer_pool[i],
            "store_id": completed_store_pool[i],
            "order_status": "Completed",
        })
    for st in non_comp_statuses:
        m_idx = rng.choices(range(24), weights=MONTH_WEIGHTS, k=1)[0]
        m_first, m_days = month_starts[m_idx]
        odate = m_first + dt.timedelta(days=rng.randint(0, m_days - 1))
        order_specs.append({
            "order_date": odate,
            "customer_id": rng.randint(1, 6200),
            "store_id": rng.choices([1, 2, 3], weights=[2035, 1508, 1980], k=1)[0],
            "order_status": st,
        })
    order_specs.sort(key=lambda x: (x["order_date"], rng.random()))
    orders_rows = []
    for idx, sp in enumerate(order_specs, start=1):
        orders_rows.append({
            "order_id": idx,
            "order_code": f"ORD{idx:05d}",
            "order_date": sp["order_date"].isoformat(),
            "customer_id": sp["customer_id"],
            "store_id": sp["store_id"],
            "order_status": sp["order_status"],
            "order_total": 0,
        })
    item_counts = [1] * 6000
    extra_needed = 10060 - 6000
    for _ in range(extra_needed):
        o_idx = rng.randint(0, 5999)
        while item_counts[o_idx] >= 4:
            o_idx = rng.randint(0, 5999)
        item_counts[o_idx] += 1
    cat_avg_price = {c[0]: (c[4] + c[5]) / 2.0 for c in CATEGORIES}
    cat_target_rev = {c[0]: c[6] * 1e9 for c in CATEGORIES}
    cat_weights = [cat_target_rev[c[0]] / cat_avg_price[c[0]] for c in CATEGORIES]
    cat_ids = [c[0] for c in CATEGORIES]
    store_price_mult = {1: 1.024, 3: 1.008, 2: 0.957}

    order_items_rows = []
    item_id = 1
    for o_idx, o in enumerate(orders_rows):
        n_items = item_counts[o_idx]
        chosen_cats = rng.choices(cat_ids, weights=cat_weights, k=n_items)
        s_mult = store_price_mult[o["store_id"]]
        for cid in chosen_cats:
            prod = rng.choice(prod_by_cat[cid])
            qty = 1 if cid in (1, 2, 3, 6, 7) else rng.choices([1, 2], weights=[0.82, 0.18], k=1)[0]
            discount_pct = rng.choices([0.0, 0.02, 0.05, 0.08], weights=[0.60, 0.20, 0.15, 0.05], k=1)[0]
            unit_price = round_to_100(prod["list_price"] * s_mult)
            line_rev = round_to_100(unit_price * qty * (1.0 - discount_pct))
            c_margin = CATEGORIES[cid - 1][7]
            line_cost = round_to_100(line_rev * (1.0 - c_margin))
            unit_cost = round_to_100(line_cost / qty)
            order_items_rows.append({
                "order_item_id": item_id,
                "order_id": o["order_id"],
                "product_id": prod["product_id"],
                "quantity": qty,
                "unit_price": unit_price,
                "unit_cost": unit_cost,
                "discount_pct": discount_pct,
                "line_revenue": line_rev,
                "line_cost": line_cost,
                "_category_id": cid,
                "_store_id": o["store_id"],
                "_order_status": o["order_status"],
            })
            item_id += 1
    comp_items = [it for it in order_items_rows if it["_order_status"] == "Completed"]
    raw_cat_targets = {c[0]: c[6] for c in CATEGORIES}
    raw_sum = sum(raw_cat_targets.values())
    cat_exact_targets = {}
    running_rev = 0
    for c in CATEGORIES[:-1]:
        t = round_to_100(TARGET_TOTAL_REVENUE * (c[6] / raw_sum))
        cat_exact_targets[c[0]] = t
        running_rev += t
    cat_exact_targets[CATEGORIES[-1][0]] = TARGET_TOTAL_REVENUE - running_rev

    for cid in cat_ids:
        c_items = [it for it in comp_items if it["_category_id"] == cid]
        cur_sum = sum(it["line_revenue"] for it in c_items)
        scale = cat_exact_targets[cid] / cur_sum
        for it in c_items:
            new_rev = max(100_000, round_to_100(it["line_revenue"] * scale))
            it["line_revenue"] = new_rev
            it["unit_price"] = max(100_000, round_to_100(new_rev / (it["quantity"] * (1.0 - it["discount_pct"]))))
        diff = cat_exact_targets[cid] - sum(it["line_revenue"] for it in c_items)
        top_it = max(c_items, key=lambda x: x["line_revenue"])
        top_it["line_revenue"] += diff
    store_target_rev = {
        1: round_to_100(TARGET_TOTAL_REVENUE * (9.59 / 25.42)),
        3: round_to_100(TARGET_TOTAL_REVENUE * (9.19 / 25.42)),
        2: TARGET_TOTAL_REVENUE
           - round_to_100(TARGET_TOTAL_REVENUE * (9.59 / 25.42))
           - round_to_100(TARGET_TOTAL_REVENUE * (9.19 / 25.42)),
    }
    for _ in range(4):
        for sid in (1, 2, 3):
            s_items = [it for it in comp_items if it["_store_id"] == sid]
            cur_s = sum(it["line_revenue"] for it in s_items)
            sf = store_target_rev[sid] / cur_s
            for it in s_items:
                it["line_revenue"] = max(100_000, round_to_100(it["line_revenue"] * sf))
        for cid in cat_ids:
            c_items = [it for it in comp_items if it["_category_id"] == cid]
            cur_c = sum(it["line_revenue"] for it in c_items)
            cf = cat_exact_targets[cid] / cur_c
            for it in c_items:
                it["line_revenue"] = max(100_000, round_to_100(it["line_revenue"] * cf))
            diff = cat_exact_targets[cid] - sum(it["line_revenue"] for it in c_items)
            top_it = max(c_items, key=lambda x: x["line_revenue"])
            top_it["line_revenue"] += diff
    rev_diff = TARGET_TOTAL_REVENUE - sum(it["line_revenue"] for it in comp_items)
    if rev_diff != 0:
        comp_items[0]["line_revenue"] += rev_diff
    for it in comp_items:
        denom = it["quantity"] * (1.0 - it["discount_pct"])
        up = round_to_100(it["line_revenue"] / denom)
        it["unit_price"] = max(100_000, min(95_000_000, up))
    store_margin_bias = {1: -0.0002, 3: -0.0002, 2: +0.0006}
    for it in comp_items:
        cid = it["_category_id"]
        sid = it["_store_id"]
        m = CATEGORIES[cid - 1][7] + store_margin_bias[sid]
        it["line_cost"] = round_to_100(it["line_revenue"] * (1.0 - m))
        it["unit_cost"] = round_to_100(it["line_cost"] / it["quantity"])
    cur_cost = sum(it["line_cost"] for it in comp_items)
    cost_scale = TARGET_TOTAL_COST / cur_cost
    for it in comp_items:
        it["line_cost"] = round_to_100(it["line_cost"] * cost_scale)
        it["unit_cost"] = round_to_100(it["line_cost"] / it["quantity"])
    cost_diff = TARGET_TOTAL_COST - sum(it["line_cost"] for it in comp_items)
    if cost_diff != 0:
        comp_items[0]["line_cost"] += cost_diff
    order_rev_map = defaultdict(int)
    for it in order_items_rows:
        order_rev_map[it["order_id"]] += it["line_revenue"]
    for o in orders_rows:
        o["order_total"] = order_rev_map[o["order_id"]]
    eligible_comp = [o for o in orders_rows if o["order_status"] == "Completed" and o["order_total"] >= 3_000_000]
    eligible_non = [o for o in orders_rows if o["order_status"] != "Completed" and o["order_total"] >= 3_000_000]
    rng.shuffle(eligible_comp)
    rng.shuffle(eligible_non)
    n_non_split = min(19, len(eligible_non))
    n_comp_split = 259 - n_non_split
    eligible_comp_sorted = sorted(eligible_comp, key=lambda x: x["order_total"], reverse=True)
    target_avg = TARGET_PAYMENT_TRAP_EXTRA / n_comp_split
    eligible_comp_sorted.sort(key=lambda x: abs(x["order_total"] - target_avg))
    split_comp = eligible_comp_sorted[:n_comp_split]
    non_split_comp = eligible_comp_sorted[n_comp_split:]
    cur_extra = sum(o["order_total"] for o in split_comp)
    for _ in range(3000):
        delta = TARGET_PAYMENT_TRAP_EXTRA - cur_extra
        if abs(delta) < 50_000:
            break
        i = rng.randrange(len(split_comp))
        j = rng.randrange(len(non_split_comp))
        new_extra = cur_extra - split_comp[i]["order_total"] + non_split_comp[j]["order_total"]
        if abs(TARGET_PAYMENT_TRAP_EXTRA - new_extra) < abs(delta):
            split_comp[i], non_split_comp[j] = non_split_comp[j], split_comp[i]
            cur_extra = new_extra
    residual = TARGET_PAYMENT_TRAP_EXTRA - cur_extra
    if residual != 0:
        split_ids = {o["order_id"] for o in split_comp}
        non_split_ids = {o["order_id"] for o in non_split_comp}
        item_a = next(it for it in comp_items if it["order_id"] in split_ids and it["line_revenue"] > 1_000_000)
        item_b = next(
            it for it in comp_items
            if it["order_id"] in non_split_ids
            and it["_category_id"] == item_a["_category_id"]
            and it["_store_id"] == item_a["_store_id"]
            and it["line_revenue"] > 1_000_000
        )
        item_a["line_revenue"] += residual
        item_b["line_revenue"] -= residual
        o_map = {o["order_id"]: o for o in orders_rows}
        o_map[item_a["order_id"]]["order_total"] += residual
        o_map[item_b["order_id"]]["order_total"] -= residual

    split_order_ids = {o["order_id"] for o in split_comp} | {o["order_id"] for o in eligible_non[:n_non_split]}

    payment_methods = ["Chuyển khoản", "Tiền mặt", "Thẻ tín dụng", "VNPay QR"]
    payments_rows = []
    pay_id = 1
    for o in orders_rows:
        odate = dt.date.fromisoformat(o["order_date"])
        if o["order_id"] in split_order_ids:
            deposit = round_to_100(o["order_total"] * 0.40)
            remain = o["order_total"] - deposit
            payments_rows.append({
                "payment_id": pay_id,
                "order_id": o["order_id"],
                "payment_method": "Chuyển khoản",
                "payment_amount": deposit,
                "payment_date": odate.isoformat(),
            })
            pay_id += 1
            payments_rows.append({
                "payment_id": pay_id,
                "order_id": o["order_id"],
                "payment_method": "Tiền mặt",
                "payment_amount": remain,
                "payment_date": (odate + dt.timedelta(days=rng.randint(1, 3))).isoformat(),
            })
            pay_id += 1
        else:
            payments_rows.append({
                "payment_id": pay_id,
                "order_id": o["order_id"],
                "payment_method": rng.choices(payment_methods, weights=[0.42, 0.30, 0.16, 0.12], k=1)[0],
                "payment_amount": o["order_total"],
                "payment_date": odate.isoformat(),
            })
            pay_id += 1
    def write_csv(filename: str, fieldnames: list[str], rows: list[dict]):
        path = os.path.join(output_dir, filename)
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            w.writeheader()
            w.writerows(rows)

    write_csv("oltp_categories.csv", ["category_id", "category_code", "category_name", "target_margin"], categories_rows)
    write_csv("oltp_brands.csv", ["brand_id", "brand_name"], brands_rows)
    write_csv("oltp_stores.csv", ["store_id", "store_name", "city", "region", "channel_type"], stores_rows)
    write_csv("oltp_products.csv", ["product_id", "sku", "product_name", "category_id", "brand_id", "list_price", "standard_cost"], products_rows)
    write_csv("oltp_customers.csv", ["customer_id", "customer_code", "segment", "city", "region", "registered_date"], customers_rows)
    write_csv("oltp_orders.csv", ["order_id", "order_code", "order_date", "customer_id", "store_id", "order_status", "order_total"], orders_rows)
    write_csv("oltp_order_items.csv", ["order_item_id", "order_id", "product_id", "quantity", "unit_price", "unit_cost", "discount_pct", "line_revenue", "line_cost"], order_items_rows)
    write_csv("oltp_payments.csv", ["payment_id", "order_id", "payment_method", "payment_amount", "payment_date"], payments_rows)
    comp_orders = [o for o in orders_rows if o["order_status"] == "Completed"]
    tot_rev = sum(it["line_revenue"] for it in comp_items)
    tot_cost = sum(it["line_cost"] for it in comp_items)
    tot_prof = tot_rev - tot_cost
    aov = tot_rev / len(comp_orders)
    margin = tot_prof / tot_rev * 100

    cust_order_cnt = defaultdict(int)
    for o in comp_orders:
        cust_order_cnt[o["customer_id"]] += 1
    unique_custs = len(cust_order_cnt)
    repeat_custs = sum(1 for c, cnt in cust_order_cnt.items() if cnt >= 2)

    pay_cnt_by_order = defaultdict(int)
    for p in payments_rows:
        pay_cnt_by_order[p["order_id"]] += 1
    trap_rev = sum(it["line_revenue"] * pay_cnt_by_order[it["order_id"]] for it in comp_items)

    print("Verification summary:")
    print(f"Categories: {len(categories_rows)}, Brands: {len(brands_rows)}, Products: {len(products_rows)}")
    print(f"Stores: {len(stores_rows)}, Customers: {len(customers_rows)}")
    print(f"Orders: {len(orders_rows)} (Completed: {len(comp_orders)})")
    print(f"Order Items: {len(order_items_rows)} (Completed items: {len(comp_items)})")
    print(f"Payments: {len(payments_rows)}")
    print(f"Total Net Revenue : {tot_rev:,} VND (Target: {TARGET_TOTAL_REVENUE:,})")
    print(f"Total Gross Profit: {tot_prof:,} VND (Target: {TARGET_TOTAL_PROFIT:,})")
    print(f"Gross Margin      : {margin:.2f}% (Target: 12.99%)")
    print(f"AOV               : {aov:,.0f} VND (Target: 4,603,141)")
    print(f"Repeat Customers  : {repeat_custs}/{unique_custs} = {repeat_custs/unique_custs*100:.2f}% (Target: 1415/3445 = 41.07%)")
    print(f"Payment JOIN Trap : {trap_rev:,} VND (+{(trap_rev/tot_rev - 1)*100:.2f}%) (Target: 27,223,548,400)")

    print("\n--- Store Breakdown ---")
    for s in STORES:
        s_ord = [o for o in comp_orders if o["store_id"] == s[0]]
        s_it = [it for it in comp_items if it["_store_id"] == s[0]]
        sr = sum(it["line_revenue"] for it in s_it)
        sp = sum(it["line_revenue"] - it["line_cost"] for it in s_it)
        print(f"  {s[1]:22s}: {sr/1e9:.2f} ty | {len(s_ord)} orders | margin {sp/sr*100:.2f}%")

    print("\n--- Category Breakdown ---")
    for c in CATEGORIES:
        c_it = [it for it in comp_items if it["_category_id"] == c[0]]
        cr = sum(it["line_revenue"] for it in c_it)
        cp = sum(it["line_revenue"] - it["line_cost"] for it in c_it)
        print(f"  {c[2]:26s}: {cr/1e9:.2f} ty | margin {cp/cr*100:.1f}%")

    return {
        "total_revenue": tot_rev,
        "total_profit": tot_prof,
        "completed_orders": len(comp_orders),
        "trap_revenue": trap_rev,
    }


if __name__ == "__main__":
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    generate_all(os.path.join(base_dir, "data", "raw"))
