-- 1. Bảng dữ liệu thô
CREATE TABLE IF NOT EXISTS raw_transaction_events (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100),
    raw_payload JSONB NOT NULL,
    received_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- Tạo Index để tìm kiếm nhanh theo event_id và thời gian
CREATE INDEX idx_raw_event_id ON raw_transaction_events(event_id);
CREATE INDEX idx_raw_received_at ON raw_transaction_events(received_at);

-- 2. Bảng dữ liệu sạch (Bảng trung tâm)
CREATE TABLE IF NOT EXISTS clean_transaction_events (
    event_id VARCHAR(100) PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL,
    user_id VARCHAR(100) NOT NULL,
    product_id VARCHAR(100) NOT NULL,
    category VARCHAR(100) NOT NULL,
    quantity INT NOT NULL,
    unit_price NUMERIC NOT NULL,
    total_amount NUMERIC NOT NULL,
    payment_method VARCHAR(50) NOT NULL,
    payment_status VARCHAR(50) NOT NULL,
    order_status VARCHAR(50) NOT NULL,
    province VARCHAR(100) NOT NULL,
    event_time TIMESTAMP NOT NULL,
    created_at TIMESTAMP NOT NULL,
    processed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
-- Tạo Index cho các trường thường xuyên dùng để filter và train model
CREATE INDEX idx_clean_event_time ON clean_transaction_events(event_time);
CREATE INDEX idx_clean_user_id ON clean_transaction_events(user_id);

-- 3. Bảng dữ liệu lỗi
CREATE TABLE IF NOT EXISTS invalid_transaction_events (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100),
    error_type VARCHAR(100) NOT NULL,
    error_message TEXT,
    raw_payload JSONB NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_invalid_created_at ON invalid_transaction_events(created_at);

-- 4. Bảng kết quả dự đoán ML
CREATE TABLE IF NOT EXISTS transaction_predictions (
    id SERIAL PRIMARY KEY,
    event_id VARCHAR(100),
    model_name VARCHAR(100),
    model_version VARCHAR(50),
    prediction VARCHAR(50),
    risk_score NUMERIC,
    risk_level VARCHAR(50),
    reason_codes JSONB NOT NULL DEFAULT '[]'::jsonb,
    predicted_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    -- Thêm Khóa ngoại: Đảm bảo chỉ dự đoán cho các giao dịch đã có trong bảng clean
    CONSTRAINT fk_prediction_event FOREIGN KEY (event_id) REFERENCES clean_transaction_events(event_id) ON DELETE CASCADE
);
CREATE INDEX idx_pred_event_id ON transaction_predictions(event_id);
CREATE INDEX idx_pred_predicted_at ON transaction_predictions(predicted_at);

-- 5. Bảng báo cáo sự cố (Agent)
CREATE TABLE IF NOT EXISTS incident_reports (
    id SERIAL PRIMARY KEY,
    alert_type VARCHAR(100),
    severity VARCHAR(50),
    summary TEXT,
    suspected_cause TEXT,
    recommendation TEXT,
    evidence JSONB,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_incident_created_at ON incident_reports(created_at);
CREATE INDEX idx_incident_severity ON incident_reports(severity);


-- docker exec -i backend python - <<'PY'
-- from app.security import hash_password
-- print(hash_password("Admin12345"))
-- PY


-- docker exec -i postgres psql -U app -d ecommerce_streaming -v ON_ERROR_STOP=1 <<'SQL'
-- INSERT INTO users (
--     email,
--     password_hash,
--     full_name,
--     role,
--     status,
--     email_verified
-- )
-- VALUES (
--     'admin@example.com',
--     '$argon2id$v=19$m=65536,t=3,p=4$vQCLEDaSf/m+7U0feTYG8A$xCx/RDBEa+99xYTjC6Qzzk+8lWAtf8QRNzKp8pezyQs',
--     'Quản trị hệ thống',
--     'admin',
--     'active',
--     TRUE
-- )
-- ON CONFLICT (email) DO NOTHING;
-- SQL
