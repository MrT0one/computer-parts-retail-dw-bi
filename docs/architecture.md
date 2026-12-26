# Kiến trúc hệ thống

1. **OLTP 3NF (`oltp.*`, B0)**: 8 bảng chuẩn hóa (`categories`, `brands`, `products`, `stores`, `customers`, `orders`, `order_items`, `payments`) với khóa chính/ngoại và 5 chỉ mục tác nghiệp.
2. **Staging & DQ Gate (`stg.dq_rejects`)**: Khử trùng theo `order_item_id`, chặn giá trị `NULL`, kiểm tra khóa ngoại và miền giá trị trước khi nạp kho.
3. **Star Schema (`dw.*`, M1)**: Bảng sự kiện `dw.fact_sales` ở mức hạt 1 dòng chi tiết đơn hàng (`order_item_id`), tách nhánh `oltp.payments`, nối 4 bảng chiều (`dim_date`, `dim_product`, `dim_customer`, `dim_store`).
4. **BI & Web App (`powerbi/`, `webapp/`)**: Kết nối trực tiếp schema `dw` cho Power BI Desktop và giao diện quản trị Flask (`http://127.0.0.1:8000`).
