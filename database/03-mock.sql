DO $$
DECLARE
    v_seller_id BIGINT;
    v_store_id BIGINT;
    v_category_id BIGINT;
    v_brand_id BIGINT;
    v_product_id BIGINT;
    
    v_store_ids BIGINT[];
    v_category_ids BIGINT[];
    v_brand_ids BIGINT[];
    
    -- Mảng dữ liệu giả để tạo tên sản phẩm phong phú hơn
    v_prefixes TEXT[] := ARRAY['Áo thun', 'Điện thoại', 'Sách', 'Laptop', 'Giày', 'Tai nghe', 'Đồng hồ', 'Balo', 'Kem dưỡng', 'Bàn phím'];
    v_suffixes TEXT[] := ARRAY['cao cấp', 'thời trang', 'chính hãng', 'giá rẻ', 'thế hệ mới', 'Pro', 'Max', 'Ultra', 'nhập khẩu', 'thông minh'];
    
    v_name TEXT;
    v_slug TEXT;
    v_price NUMERIC(14,2);
    v_sku TEXT;
    
    i INT;
    j INT;
    v_num_variants INT;
    v_rand_idx INT;
BEGIN
    -- 1. Tạo 10 Users (Sellers) và 10 Stores
    FOR i IN 1..10 LOOP
        -- Tạo User
        INSERT INTO users (email, password_hash, full_name, role, status, email_verified)
        VALUES (
            'seller' || i || '_' || floor(random() * 10000)::text || '@mock.com', 
            '$2a$10$dummyhashformockdatasecuritypurposesonly...', -- Dummy hash
            'Chủ shop ' || i, 
            'seller', 
            'active', 
            TRUE
        )
        RETURNING id INTO v_seller_id;

        -- Tạo Store cho User vừa tạo
        INSERT INTO stores (owner_id, name, slug, description, status)
        VALUES (
            v_seller_id, 
            'Cửa hàng Mock ' || i, 
            'cua-hang-mock-' || i || '-' || floor(random() * 10000)::text, 
            'Đây là cửa hàng mock dữ liệu số ' || i, 
            'approved'
        )
        RETURNING id INTO v_store_id;
    END LOOP;

    -- Lấy danh sách ID của Stores, Categories, Brands vào mảng để random
    SELECT array_agg(id) INTO v_store_ids FROM stores;
    SELECT array_agg(id) INTO v_category_ids FROM categories;
    SELECT array_agg(id) INTO v_brand_ids FROM brands;

    -- Đảm bảo có dữ liệu danh mục và thương hiệu
    IF v_category_ids IS NULL OR v_brand_ids IS NULL THEN
        RAISE EXCEPTION 'Vui lòng chạy script INSERT categories và brands trước khi tạo mock products.';
    END IF;

    -- 2. Tạo 250 Sản phẩm
    FOR i IN 1..250 LOOP
        -- Lấy ngẫu nhiên Store, Category, Brand
        v_store_id := v_store_ids[floor(random() * array_length(v_store_ids, 1) + 1)];
        v_category_id := v_category_ids[floor(random() * array_length(v_category_ids, 1) + 1)];
        v_brand_id := v_brand_ids[floor(random() * array_length(v_brand_ids, 1) + 1)];

        -- Sinh tên và slug ngẫu nhiên
        v_name := v_prefixes[floor(random() * array_length(v_prefixes, 1) + 1)] || ' ' || 
                  v_suffixes[floor(random() * array_length(v_suffixes, 1) + 1)] || ' ' || i;
        v_slug := 'san-pham-' || i || '-' || floor(random() * 1000000)::text;

        -- Insert Sản phẩm
        INSERT INTO products (
            store_id, category_id, brand_id, name, slug, 
            short_description, description, status, rating_avg, rating_count, sold_count
        )
        VALUES (
            v_store_id, v_category_id, v_brand_id, v_name, v_slug, 
            'Mô tả ngắn gọn cho ' || v_name, 
            'Đây là mô tả chi tiết rất dài cho sản phẩm ' || v_name || '. Bao gồm các tính năng ưu việt, hướng dẫn sử dụng và chính sách bảo hành.', 
            'active',
            round((random() * 2 + 3)::numeric, 2), -- Rating từ 3.00 đến 5.00
            floor(random() * 500), -- Số lượt đánh giá ngẫu nhiên
            floor(random() * 1500) -- Số lượng đã bán ngẫu nhiên
        )
        RETURNING id INTO v_product_id;

        -- 3. Tạo Hình ảnh cho sản phẩm (2 ảnh mỗi sản phẩm)
        INSERT INTO product_images (product_id, url, alt_text, sort_order)
        VALUES 
        (v_product_id, 'https://picsum.photos/seed/' || v_product_id || 'a/800/800', v_name || ' góc 1', 1),
        (v_product_id, 'https://picsum.photos/seed/' || v_product_id || 'b/800/800', v_name || ' góc 2', 2);

        -- 4. Tạo Biến thể (Variants) cho sản phẩm (từ 1 đến 3 biến thể)
        v_num_variants := floor(random() * 3) + 1;
        
        FOR j IN 1..v_num_variants LOOP
            -- Tính toán giá tiền (từ 50,000 đến 2,000,000)
            v_price := (floor(random() * 195) + 5) * 10000; 
            v_sku := 'SKU-' || v_product_id || '-' || j || '-' || floor(random() * 1000)::text;

            INSERT INTO product_variants (
                product_id, sku, title, attributes, 
                price, compare_at_price, stock_quantity, low_stock_threshold
            )
            VALUES (
                v_product_id, 
                v_sku, 
                CASE 
                    WHEN v_num_variants = 1 THEN 'Mặc định' 
                    ELSE 'Phân loại ' || j 
                END,
                ('{"Màu sắc": "Ngẫu nhiên", "Kích thước": "' || (CASE WHEN j=1 THEN 'S' WHEN j=2 THEN 'M' ELSE 'L' END) || '"}')::jsonb,
                v_price,
                v_price + (floor(random() * 5) * 50000), -- compare_at_price luôn lớn hơn hoặc bằng price
                floor(random() * 500) + 10, -- Số lượng tồn kho (10 - 500)
                5
            );
        END LOOP;
    END LOOP;
END $$;