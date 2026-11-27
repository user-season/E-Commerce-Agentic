-- Additive, repeatable catalog seed for local demos.
-- Prerequisite: run 03-init_mock.sql first (04/05 are optional and may follow).
-- This seed adds 400 public-listable products to its own UUID namespace and
-- uses category-specific Unsplash product photos. Existing seeded image URLs
-- are refreshed on rerun only when their product and variant IDs still match.

BEGIN;

DO $$
BEGIN
    IF (SELECT COUNT(*) FROM categories
        WHERE id IN (
            '00000003-0000-0000-0005-000000000001',
            '00000003-0000-0000-0005-000000000002',
            '00000003-0000-0000-0005-000000000003',
            '00000003-0000-0000-0005-000000000004',
            '00000003-0000-0000-0005-000000000005',
            '00000003-0000-0000-0005-000000000006',
            '00000003-0000-0000-0005-000000000007',
            '00000003-0000-0000-0005-000000000008',
            '00000003-0000-0000-0005-000000000009',
            '00000003-0000-0000-0005-000000000010'
        ) AND is_active) <> 10 THEN
        RAISE EXCEPTION 'Demo catalog seed requires the 10 active root categories from 03-init_mock.sql';
    END IF;

    IF (SELECT COUNT(*) FROM shops
        WHERE id IN (
            '00000003-0000-0000-0004-000000000001',
            '00000003-0000-0000-0004-000000000002',
            '00000003-0000-0000-0004-000000000003',
            '00000003-0000-0000-0004-000000000004',
            '00000003-0000-0000-0004-000000000005',
            '00000003-0000-0000-0004-000000000006',
            '00000003-0000-0000-0004-000000000007',
            '00000003-0000-0000-0004-000000000008',
            '00000003-0000-0000-0004-000000000009',
            '00000003-0000-0000-0004-000000000010'
        ) AND status = 'active' AND NOT is_on_vacation) <> 10 THEN
        RAISE EXCEPTION 'Demo catalog seed requires the 10 active, available shops from 03-init_mock.sql';
    END IF;

    IF (SELECT COUNT(*) FROM brands
        WHERE id IN (
            '00000003-0000-0000-0006-000000000001',
            '00000003-0000-0000-0006-000000000002',
            '00000003-0000-0000-0006-000000000003',
            '00000003-0000-0000-0006-000000000004',
            '00000003-0000-0000-0006-000000000005',
            '00000003-0000-0000-0006-000000000006',
            '00000003-0000-0000-0006-000000000007',
            '00000003-0000-0000-0006-000000000008',
            '00000003-0000-0000-0006-000000000009',
            '00000003-0000-0000-0006-000000000010'
        )) <> 10 THEN
        RAISE EXCEPTION 'Demo catalog seed requires the 10 brands from 03-init_mock.sql';
    END IF;
END $$;

-- Curated product titles, category-specific descriptions and price bands.
-- Forty distinct listings per existing root category; no generated "Model N" names.
CREATE TEMP TABLE _demo_catalog_seed ON COMMIT DROP AS
WITH catalog_groups (group_num, category_id, shop_num, brand_ids, names, description, base_price, step_price) AS (
    VALUES
    (1, '00000003-0000-0000-0005-000000000001'::uuid, 1,
     ARRAY['00000003-0000-0000-0006-000000000001'::uuid,'00000003-0000-0000-0006-000000000002'::uuid,'00000003-0000-0000-0006-000000000004'::uuid,NULL::uuid],
     ARRAY[
       'Điện thoại Samsung Galaxy A55 5G 256GB','Điện thoại Samsung Galaxy A35 5G 128GB','Điện thoại Samsung Galaxy S23 FE 256GB','Điện thoại Samsung Galaxy A25 5G 128GB','Điện thoại Samsung Galaxy Z Flip5 256GB',
       'Điện thoại Xiaomi Redmi Note 13 Pro 5G 256GB','Điện thoại Xiaomi Redmi Note 13 128GB','Điện thoại Xiaomi 13T 256GB','Điện thoại Xiaomi Redmi 13C 128GB','Điện thoại Xiaomi POCO X6 Pro 256GB',
       'Điện thoại iPhone 15 128GB','Điện thoại iPhone 14 128GB','Điện thoại iPhone 15 Pro 256GB','Điện thoại iPhone 13 128GB','Điện thoại iPhone SE 2022 128GB',
       'Điện thoại Android 5G Nova X12 256GB','Điện thoại màn hình lớn Vista Max 128GB','Điện thoại pin bền Terra One 128GB','Điện thoại nhỏ gọn MiniGo 5G 128GB','Điện thoại phổ thông KeyTalk 4G',
       'Ốp lưng chống sốc trong suốt viền nhám','Ốp lưng silicone mềm màu pastel','Ốp lưng chống sốc có chân đế','Ốp lưng da gập kèm ngăn thẻ','Miếng dán màn hình kính cường lực 9H',
       'Miếng dán camera chống trầy bộ đôi','Cáp sạc USB-C bọc dù dài 1 mét','Cáp sạc USB-C to Lightning dài 1 mét','Củ sạc nhanh USB-C 20W một cổng','Củ sạc nhanh GaN 35W hai cổng',
       'Pin sạc dự phòng 10000mAh mỏng nhẹ','Pin sạc dự phòng 20000mAh PD 20W','Giá đỡ điện thoại để bàn gập gọn','Giá đỡ điện thoại nam châm trên xe','Tai nghe có dây USB-C tích hợp micro',
       'Bộ chuyển đổi USB-C sang jack 3.5mm','Bộ chuyển đổi USB-C đa cổng HDMI','Kính cường lực riêng tư chống nhìn trộm','Túi đựng điện thoại chống nước IPX8','Bộ vệ sinh màn hình và ống kính'
     ]::text[],
     'Thiết bị di động và phụ kiện dùng hằng ngày, mô tả thông số rõ ràng, tiện cho học tập, liên lạc và làm việc.', 90000::numeric, 25000::numeric),
    (2, '00000003-0000-0000-0005-000000000002'::uuid, 1,
     ARRAY['00000003-0000-0000-0006-000000000005'::uuid,'00000003-0000-0000-0006-000000000010'::uuid,'00000003-0000-0000-0006-000000000004'::uuid,NULL::uuid],
     ARRAY[
       'Laptop ASUS Vivobook 15 i5 16GB 512GB','Laptop ASUS Zenbook 14 OLED 16GB 512GB','Laptop ASUS TUF Gaming A15 RTX 4050','Laptop ASUS Vivobook Go 15 Ryzen 5','Laptop văn phòng NovaBook 14 i5 16GB',
       'Laptop học tập StudyMate 14 Ryzen 5','Laptop mỏng nhẹ AirLite 13 16GB','Laptop đồ họa CreatorBook 16 RTX 4060','Laptop doanh nhân WorkPro 14 32GB','Laptop gaming Arena 15 RTX 4060',
       'Màn hình IPS 24 inch Full HD 100Hz','Màn hình IPS 27 inch QHD 165Hz','Màn hình đồ họa 27 inch 4K','Màn hình văn phòng 22 inch Full HD','Màn hình di động 15.6 inch USB-C',
       'Bàn phím cơ Logitech 87 phím switch linear','Bàn phím cơ Logitech 98 phím hot-swap','Bàn phím Logitech không dây đa thiết bị','Bàn phím Logitech văn phòng full-size yên tĩnh','Bàn phím gaming Logitech RGB 104 phím',
       'Chuột Logitech không dây công thái học 2.4GHz','Chuột gaming Logitech cảm biến 12000 DPI','Chuột Logitech Bluetooth silent đa thiết bị','Chuột Logitech văn phòng USB có dây','Chuột Logitech du lịch gập gọn Bluetooth',
       'Ổ cứng SSD NVMe 1TB PCIe 4.0','Ổ cứng SSD NVMe 512GB PCIe 3.0','Ổ cứng SSD SATA 1TB 2.5 inch','Ổ cứng di động 2TB USB 3.2','RAM laptop DDR4 16GB 3200MHz',
       'RAM desktop DDR5 32GB 6000MHz','Hub USB-C 7 trong 1 HDMI 4K','Docking station USB-C hai màn hình','Đế tản nhiệt laptop 15.6 inch','Webcam Full HD có nắp che riêng tư',
       'Tai nghe chụp tai họp trực tuyến USB','Bộ phát Wi-Fi 6 AX3000 hai băng tần','Router Wi-Fi mesh hai thiết bị','Túi chống sốc laptop 14 inch','Balo laptop 15.6 inch chống nước'
     ]::text[],
     'Thiết bị máy tính cho học tập, văn phòng và sáng tạo nội dung; lựa chọn cấu hình, kích thước và kết nối phù hợp nhu cầu.', 220000::numeric, 50000::numeric),
    (3, '00000003-0000-0000-0005-000000000003'::uuid, 5,
     ARRAY['00000003-0000-0000-0006-000000000003'::uuid,'00000003-0000-0000-0006-000000000002'::uuid,'00000003-0000-0000-0006-000000000004'::uuid,NULL::uuid],
     ARRAY[
       'Tai nghe Sony WH-CH720N chống ồn','Tai nghe Sony WF-C700N true wireless','Tai nghe chụp tai StudioBeat Pro','Tai nghe Bluetooth thể thao FlexFit','Tai nghe gaming có dây ArenaSound',
       'Tai nghe true wireless PocketBuds 2','Tai nghe chụp tai trẻ em giới hạn âm lượng','Tai nghe kiểm âm Monitor One','Tai nghe USB-C đàm thoại rõ tiếng','Tai nghe open-ear chạy bộ AirRun',
       'Loa Bluetooth Sony SRS-XB100 mini','Loa Bluetooth chống nước WaveBox 20W','Loa di động pin 12 giờ CampSound','Loa bookshelf Bluetooth Stereo 50W','Loa thanh TV 2.1 kèm loa siêu trầm',
       'Loa karaoke Bluetooth kèm micro không dây','Loa máy tính 2.0 USB nhỏ gọn','Loa thông minh điều khiển giọng nói HomeVoice','Micro USB condenser thu podcast','Micro không dây cài áo hai bộ phát',
       'Micro dynamic livestream cổng USB-C','Soundbar máy tính RGB có Bluetooth','Bộ thu phát Bluetooth cho dàn âm thanh','DAC USB-C nghe nhạc độ phân giải cao','Bộ chuyển âm thanh quang học sang RCA',
       'Webcam streaming 2K có micro kép','Đèn livestream vòng 10 inch kèm tripod','Chân đế micro để bàn chống rung','Bông lọc gió micro podcast','Tấm tiêu âm phòng thu mini 12 miếng',
       'Bộ chia tai nghe 3.5mm hai người nghe','Cáp âm thanh AUX bọc dù 2 mét','Cáp quang âm thanh TV 1.5 mét','Đệm tai thay thế cho tai nghe chụp tai','Hộp đựng tai nghe chống sốc',
       'Giá treo tai nghe dưới bàn','Bộ vệ sinh tai nghe và hộp sạc','Máy ghi âm kỹ thuật số bỏ túi','Máy nghe nhạc Bluetooth 64GB','Bộ điều khiển âm lượng USB để bàn'
     ]::text[],
     'Thiết bị âm thanh và phụ kiện giải trí với thông tin về kết nối, thời lượng sử dụng và nhu cầu nghe, họp hoặc sáng tạo.', 120000::numeric, 35000::numeric),
    (4, '00000003-0000-0000-0005-000000000004'::uuid, 3,
     ARRAY['00000003-0000-0000-0006-000000000008'::uuid,'00000003-0000-0000-0006-000000000006'::uuid,'00000003-0000-0000-0006-000000000007'::uuid,NULL::uuid],
     ARRAY[
       'Áo thun nam cotton basic cổ tròn','Áo thun nam oversize in hình tối giản','Áo polo nam pique thoáng mát','Áo sơ mi nam Oxford tay dài','Áo sơ mi nam linen tay ngắn',
       'Áo sơ mi nam công sở chống nhăn','Áo khoác bomber nam nhẹ','Áo khoác gió nam chống nước nhẹ','Áo hoodie nam nỉ bông','Áo sweater nam dệt kim cổ tròn',
       'Quần jeans nam slim fit xanh đậm','Quần jeans nam straight fit xanh sáng','Quần kaki nam ống đứng','Quần tây nam slim fit công sở','Quần jogger nam cotton co giãn',
       'Quần short nam thể thao nhanh khô','Quần short nam kaki túi chéo','Áo ba lỗ nam tập gym co giãn','Bộ đồ mặc nhà nam cotton','Đồ lót nam boxer cotton 3 chiếc',
       'Áo vest nam casual một nút','Áo blazer nam công sở nhẹ','Áo len nam cổ lọ dệt mịn','Áo cardigan nam cài nút','Áo chống nắng nam có mũ',
       'Áo mưa bộ nam vải nhẹ','Giày sneaker nam trắng tối giản','Giày lười nam da tổng hợp','Dép sandal nam quai ngang','Dép đi trong nhà nam đế êm',
       'Thắt lưng nam khóa kim loại','Ví nam gập đôi nhiều ngăn','Ví nam cầm tay khóa kéo','Tất nam cổ ngắn cotton 5 đôi','Tất nam công sở cổ dài 3 đôi',
       'Mũ lưỡi trai nam điều chỉnh vòng đầu','Balo nam đi làm ngăn laptop','Túi đeo chéo nam canvas','Khăn choàng nam dệt nhẹ','Găng tay nam chống nắng cảm ứng'
     ]::text[],
     'Trang phục và phụ kiện nam cho đi làm, đi chơi và vận động; ưu tiên chất liệu dễ mặc, kiểu dáng cơ bản và lựa chọn kích cỡ.', 99000::numeric, 20000::numeric),
    (5, '00000003-0000-0000-0005-000000000005'::uuid, 3,
     ARRAY['00000003-0000-0000-0006-000000000008'::uuid,'00000003-0000-0000-0006-000000000007'::uuid,'00000003-0000-0000-0006-000000000006'::uuid,NULL::uuid],
     ARRAY[
       'Áo thun nữ cotton cổ tròn basic','Áo thun nữ oversize tay lỡ','Áo kiểu nữ cổ vuông tay phồng','Áo sơ mi nữ lụa tay dài','Áo sơ mi nữ linen cổ đức',
       'Áo blouse nữ công sở nơ cổ','Áo polo nữ pique ôm vừa','Áo cardigan nữ dệt mỏng','Áo len nữ cổ lọ dáng rộng','Áo hoodie nữ nỉ mềm',
       'Áo khoác nữ denim dáng ngắn','Áo khoác nữ chống nắng UV','Áo blazer nữ một nút thanh lịch','Đầm midi nữ hoa nhí tay ngắn','Đầm sơ mi nữ thắt đai',
       'Đầm dự tiệc nữ dáng chữ A','Chân váy nữ chữ A dài qua gối','Chân váy nữ xếp ly midi','Chân váy jean nữ cạp cao','Quần jean nữ straight fit xanh đậm',
       'Quần jean nữ ống rộng cạp cao','Quần tây nữ ống đứng công sở','Quần culottes nữ vải mềm','Quần legging nữ tập luyện co giãn','Quần short nữ kaki cạp cao',
       'Bộ đồ mặc nhà nữ cotton thoáng mát','Đồ ngủ nữ satin hai dây','Áo ngực nữ không gọng mềm mại','Áo ngực thể thao nữ nâng đỡ vừa','Quần lót nữ cotton 5 chiếc',
       'Giày sneaker nữ đế nhẹ','Giày búp bê nữ mũi tròn','Dép sandal nữ quai mảnh','Túi tote nữ canvas khóa kéo','Túi đeo chéo nữ mini',
       'Ví nữ gập ba nhiều ngăn','Khăn lụa nữ họa tiết hình học','Mũ bucket nữ vành mềm','Tất nữ cổ thấp cotton 5 đôi','Thắt lưng nữ bản nhỏ khóa kim loại'
     ]::text[],
     'Trang phục nữ dễ phối cho đi làm và đi chơi; mô tả phom dáng, chất liệu và kích cỡ để chọn sản phẩm phù hợp.', 109000::numeric, 22000::numeric),
    (6, '00000003-0000-0000-0005-000000000006'::uuid, 2,
     ARRAY['00000003-0000-0000-0006-000000000009'::uuid,'00000003-0000-0000-0006-000000000004'::uuid,NULL::uuid],
     ARRAY[
       'Nồi cơm điện tử 1.8 lít lòng chống dính','Nồi cơm điện mini 0.8 lít cho một người','Nồi chiên không dầu 5 lít điều khiển cơ','Nồi chiên không dầu 7 lít hai tầng','Ấm siêu tốc inox 1.7 lít tự ngắt',
       'Ấm đun nước thủy tinh 1.8 lít','Máy xay sinh tố cầm tay 600W','Máy xay đa năng cối thủy tinh 1.5 lít','Máy ép chậm trái cây miệng rộng','Máy pha cà phê nhỏ giọt 6 tách',
       'Máy lọc không khí phòng ngủ HEPA','Quạt đứng 5 cánh điều khiển từ xa','Quạt tuần hoàn không khí để bàn','Máy hút bụi không dây lực hút 18kPa','Robot hút bụi lau nhà điều hướng laser',
       'Bếp từ đơn 2000W mặt kính chịu nhiệt','Bếp hồng ngoại đơn 2200W','Lò vi sóng cơ 20 lít','Lò nướng để bàn 30 lít có xiên quay','Máy rửa chén mini để bàn 6 bộ',
       'Tủ lạnh mini 90 lít tiết kiệm điện','Máy giặt cửa trước 9kg inverter','Máy sấy quần áo thông hơi 7kg','Bàn ủi hơi nước đứng 1800W','Bàn ủi hơi nước cầm tay gấp gọn',
       'Máy sấy tóc ion âm 1800W','Máy tạo kiểu tóc đa năng 5 đầu','Máy cạo râu điện chống nước','Máy tăm nước gia đình 5 chế độ','Máy massage cổ vai gáy nhiệt hồng ngoại',
       'Máy lọc nước để bàn 5 cấp lọc','Máy hút ẩm phòng ngủ 12 lít mỗi ngày','Máy phun sương tạo ẩm 4 lít','Đèn bắt muỗi lưới điện an toàn','Máy may mini gia đình hai tốc độ',
       'Máy làm sữa hạt 1.2 lít tự vệ sinh','Máy đánh trứng cầm tay 5 tốc độ','Nồi áp suất điện 5 lít đa chức năng','Máy làm bánh mì gia đình 12 chế độ','Máy sưởi gốm phòng nhỏ có hẹn giờ'
     ]::text[],
     'Thiết bị gia dụng phục vụ nấu nướng, vệ sinh và chăm sóc cá nhân; nêu dung tích, công suất hoặc chức năng chính để dễ so sánh.', 249000::numeric, 45000::numeric),
    (7, '00000003-0000-0000-0005-000000000007'::uuid, 8,
     ARRAY['00000003-0000-0000-0006-000000000009'::uuid,'00000003-0000-0000-0006-000000000004'::uuid,NULL::uuid],
     ARRAY[
       'Đèn bàn LED chống cận 3 mức sáng','Đèn ngủ cảm biến ánh sáng đầu giường','Đèn cây đứng phòng khách chao vải','Đèn thả trần tối giản chao kim loại','Đèn dây trang trí phòng ngủ 10 mét',
       'Kệ sách 5 tầng khung thép gỗ MDF','Kệ treo tường gỗ thông bộ 3 chiếc','Kệ gia vị nhà bếp 2 tầng chống gỉ','Kệ nhà tắm góc hút chân không','Kệ giày dép 5 tầng lắp ráp',
       'Bàn làm việc gấp gọn 100cm','Bàn trà phòng khách mặt gỗ chân thép','Ghế công thái học lưng lưới điều chỉnh','Ghế đôn gỗ bọc nệm nhỏ gọn','Gương soi toàn thân khung gỗ',
       'Gương trang điểm để bàn có đèn LED','Rèm cửa cản sáng hai lớp 1.5 mét','Thảm trải sàn phòng khách 160x230cm','Thảm chùi chân sợi microfiber thấm hút','Gối tựa sofa vải bố 45x45cm',
       'Chăn mỏng cotton bốn mùa 1.8x2 mét','Bộ ga giường cotton 4 món size 1.6m','Gối ngủ memory foam nâng đỡ cổ','Tủ vải lắp ráp 6 ngăn cửa kéo','Hộp đựng đồ trong suốt có nắp 30 lít',
       'Giỏ đựng quần áo có nắp 60 lít','Bình giữ nhiệt inox 500ml nắp bật','Ly thủy tinh borosilicate bộ 6 chiếc','Bộ hộp thủy tinh đựng thực phẩm 5 món','Thớt tre kháng khuẩn hai mặt',
       'Bộ dao bếp inox 5 món kèm giá','Nồi inox đáy từ bộ 3 chiếc','Chảo chống dính đáy từ 28cm','Hộp đựng trà cà phê kín khí bộ 3','Máy khuếch tán tinh dầu gỗ vân đá',
       'Tinh dầu sả chanh thiên nhiên 10ml','Đồng hồ treo tường im lặng 30cm','Khung ảnh để bàn gỗ bộ 3 chiếc','Tấm lót bàn ăn giả mây 4 chiếc','Bộ dụng cụ vệ sinh khe hẹp 5 món'
     ]::text[],
     'Đồ dùng nhà cửa và trang trí giúp sắp xếp không gian gọn gàng; thông tin kích thước, chất liệu và số lượng được thể hiện rõ.', 69000::numeric, 18000::numeric),
    (8, '00000003-0000-0000-0005-000000000008'::uuid, 6,
     ARRAY['00000003-0000-0000-0006-000000000006'::uuid,'00000003-0000-0000-0006-000000000007'::uuid,'00000003-0000-0000-0006-000000000004'::uuid,NULL::uuid],
     ARRAY[
       'Giày chạy bộ Nike Revolution 7 nam','Giày chạy bộ Adidas Duramo SL nữ','Giày chạy bộ đường dài PaceFlow 2','Giày trail chống trượt địa hình','Giày tập gym đế phẳng ổn định',
       'Giày bóng đá sân cỏ nhân tạo TF','Giày bóng rổ cổ cao đệm khí','Dép thể thao quai ngang EVA','Áo chạy bộ nam nhanh khô phản quang','Áo chạy bộ nữ tay ngắn thoáng khí',
       'Áo tập gym nam co giãn bốn chiều','Áo bra thể thao nữ nâng đỡ vừa','Quần legging nữ tập yoga cạp cao','Quần short chạy bộ nam có lót trong','Quần short thể thao nữ túi khóa kéo',
       'Bộ đồ bóng đá trẻ em thoáng khí','Áo khoác thể thao unisex chống gió','Tất chạy bộ cổ trung chống phồng rộp','Tất thể thao cổ cao đệm gót 3 đôi','Balo chạy bộ 8 lít kèm túi nước',
       'Bình nước thể thao Tritan 750ml','Bình giữ nhiệt thể thao 1 lít có quai','Túi đeo hông chạy bộ chống nước','Đai chạy bộ đựng điện thoại co giãn','Đồng hồ bấm giờ thể thao chống nước',
       'Dây nhảy tốc độ vòng bi thép','Thảm yoga TPE chống trượt 6mm','Thảm tập thể lực gấp gọn 10mm','Bóng yoga 65cm kèm bơm tay','Bóng tập gym cao su đường kính 20cm',
       'Dây kháng lực vải bộ 5 mức lực','Dây đàn hồi tập thể lực có tay cầm','Con lăn massage cơ bắp 45cm','Con lăn tập bụng hai bánh có trợ lực','Tạ tay bọc cao su cặp 2kg',
       'Găng tay tập gym chống trượt','Băng quấn cổ tay tập tạ cặp đôi','Kính bơi chống mờ kèm nút tai','Vợt cầu lông carbon nhẹ kèm bao','Lều cắm trại 2 người chống mưa nhẹ'
     ]::text[],
     'Dụng cụ và trang phục thể thao cho chạy bộ, tập luyện và dã ngoại; lựa chọn kích cỡ và mức hỗ trợ theo hoạt động.', 79000::numeric, 22000::numeric),
    (9, '00000003-0000-0000-0005-000000000009'::uuid, 7,
     ARRAY[NULL::uuid],
     ARRAY[
       'Sữa rửa mặt dịu nhẹ chiết xuất rau má 120ml','Sữa rửa mặt tạo bọt amino acid 150ml','Nước tẩy trang micellar da nhạy cảm 400ml','Dầu tẩy trang thực vật 200ml','Toner cấp ẩm hyaluronic acid 200ml',
       'Toner rau má làm dịu da 180ml','Serum vitamin C 10% sáng da 30ml','Serum niacinamide 10% hỗ trợ đều màu 30ml','Serum hyaluronic acid cấp ẩm 30ml','Serum retinol nồng độ thấp ban đêm 30ml',
       'Kem dưỡng ẩm ceramide phục hồi da 50g','Gel dưỡng ẩm lô hội nhẹ mặt 100g','Kem chống nắng SPF50+ dạng gel 50ml','Kem chống nắng nâng tông SPF50+ 40ml','Kem chống nắng vật lý cho da nhạy cảm 50ml',
       'Mặt nạ giấy cấp ẩm bộ 10 miếng','Mặt nạ đất sét làm sạch lỗ chân lông 100g','Tẩy tế bào chết AHA dịu nhẹ 100ml','Son dưỡng môi không màu SPF15 4g','Son tint màu đỏ đất lâu trôi 4g',
       'Son kem lì màu hồng đất 5ml','Phấn phủ kiềm dầu dạng bột 8g','Kem nền mỏng nhẹ tông tự nhiên 30ml','Kem che khuyết điểm đầu cọ 6ml','Má hồng dạng kem màu đào 5g',
       'Chì kẻ mày hai đầu màu nâu tự nhiên','Mascara làm dày mi chống lem 8ml','Nước tẩy trang mắt môi dịu nhẹ 100ml','Dầu gội bưởi giảm gãy rụng 500ml','Dầu xả phục hồi tóc khô xơ 400ml',
       'Ủ tóc keratin dưỡng mềm 250ml','Serum dưỡng tóc chống xơ rối 50ml','Sữa tắm dưỡng ẩm hương trà xanh 500ml','Tẩy tế bào chết body đường nâu 250g','Kem dưỡng thể vitamin E 300ml',
       'Lăn khử mùi không cồn hương nhẹ 50ml','Nước hoa unisex hương gỗ 30ml','Bông tẩy trang cotton 200 miếng','Bộ cọ trang điểm cá nhân 8 cây','Túi đựng mỹ phẩm du lịch nhiều ngăn'
     ]::text[],
     'Sản phẩm chăm sóc da, tóc và trang điểm; hiển thị dung tích hoặc khối lượng, cách sử dụng cơ bản và thông tin dành cho demo.', 59000::numeric, 15000::numeric),
    (10, '00000003-0000-0000-0005-000000000010'::uuid, 9,
     ARRAY[NULL::uuid],
     ARRAY[
       'Sách kỹ năng quản lý thời gian hiệu quả','Sách tư duy tài chính cá nhân căn bản','Sách nhập môn đầu tư dài hạn','Sách nghệ thuật giao tiếp nơi công sở','Sách thói quen tốt mỗi ngày',
       'Sách quản trị dự án thực hành','Sách tư duy thiết kế cho người mới','Sách nhập môn lập trình Python','Sách thực hành SQL và cơ sở dữ liệu','Sách phát triển ứng dụng web cơ bản',
       'Sách học tiếng Anh giao tiếp A2','Sách ngữ pháp tiếng Anh thực hành','Sách từ vựng tiếng Anh theo chủ đề','Sách luyện nghe tiếng Anh kèm mã audio','Từ điển Anh Việt bỏ túi',
       'Tiểu thuyết trinh thám thành phố sương mù','Tiểu thuyết khoa học viễn tưởng quỹ đạo xa','Tản văn những ngày chậm rãi','Tuyển tập truyện ngắn mùa hạ','Sách thiếu nhi khám phá đại dương',
       'Truyện tranh phiêu lưu tập một','Sách tô màu sáng tạo cho trẻ 5 tuổi','Sách kỹ năng sống cho học sinh tiểu học','Sách bài tập toán tư duy lớp 4','Sách hướng dẫn vẽ màu nước nhập môn',
       'Sổ tay bìa cứng khổ A5 200 trang','Sổ lò xo kế hoạch tuần khổ B5','Sổ ghi chép chấm điểm khổ A5','Bút bi mực xanh 0.5mm hộp 10 cây','Bút gel mực đen 0.5mm hộp 6 cây',
       'Bút chì gỗ HB kèm gôm hộp 12 cây','Bút highlight pastel bộ 6 màu','Bút lông màu hai đầu bộ 24 màu','Bộ thước học sinh 4 món','Hộp bút vải canvas hai ngăn',
       'Giấy note nhiều màu 5 xấp','Giấy in A4 70gsm ram 500 tờ','Kẹp giấy màu nhiều kích cỡ hộp 100 chiếc','Bìa hồ sơ nhựa A4 bộ 10 chiếc','Bảng trắng mini để bàn kèm bút lông'
     ]::text[],
     'Sách đọc và văn phòng phẩm phục vụ học tập, ghi chú và làm việc; thông tin về nội dung, khổ giấy hoặc quy cách được ghi rõ.', 25000::numeric, 12000::numeric)
), expanded AS (
    SELECT
        ((g.group_num - 1) * 40 + item.item_num)::integer AS product_num,
        g.group_num,
        g.category_id,
        g.shop_num,
        CASE g.group_num
            WHEN 1 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 5 THEN '00000003-0000-0000-0006-000000000002'::uuid
                WHEN item.item_num BETWEEN 6 AND 10 THEN '00000003-0000-0000-0006-000000000004'::uuid
                WHEN item.item_num BETWEEN 11 AND 15 THEN '00000003-0000-0000-0006-000000000001'::uuid
            END
            WHEN 2 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 4 THEN '00000003-0000-0000-0006-000000000005'::uuid
                WHEN item.item_num BETWEEN 16 AND 25 THEN '00000003-0000-0000-0006-000000000010'::uuid
            END
            WHEN 3 THEN CASE WHEN item.item_num IN (1, 2, 11) THEN '00000003-0000-0000-0006-000000000003'::uuid END
            WHEN 8 THEN CASE
                WHEN item.item_num = 1 THEN '00000003-0000-0000-0006-000000000006'::uuid
                WHEN item.item_num = 2 THEN '00000003-0000-0000-0006-000000000007'::uuid
            END
        END AS brand_id,
        item.name AS product_name,
        g.description,
        CASE g.group_num
            WHEN 1 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 5 THEN 4500000 + ((item.item_num - 1) % 5) * 1100000
                WHEN item.item_num BETWEEN 6 AND 10 THEN 3200000 + ((item.item_num - 6) % 5) * 800000
                WHEN item.item_num BETWEEN 11 AND 15 THEN 9000000 + ((item.item_num - 11) % 5) * 2500000
                WHEN item.item_num BETWEEN 16 AND 20 THEN 2200000 + ((item.item_num - 16) % 5) * 700000
                ELSE 45000 + ((item.item_num - 21) % 10) * 40000
            END
            WHEN 2 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 10 THEN 7500000 + ((item.item_num - 1) % 10) * 1800000
                WHEN item.item_num BETWEEN 11 AND 15 THEN 1800000 + ((item.item_num - 11) % 5) * 1250000
                WHEN item.item_num BETWEEN 16 AND 25 THEN 180000 + ((item.item_num - 16) % 10) * 120000
                WHEN item.item_num BETWEEN 26 AND 31 THEN 500000 + ((item.item_num - 26) % 6) * 350000
                ELSE 250000 + ((item.item_num - 32) % 9) * 250000
            END
            WHEN 3 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 10 THEN 450000 + ((item.item_num - 1) % 10) * 400000
                WHEN item.item_num BETWEEN 11 AND 20 THEN 600000 + ((item.item_num - 11) % 10) * 500000
                WHEN item.item_num BETWEEN 21 AND 30 THEN 250000 + ((item.item_num - 21) % 10) * 275000
                ELSE 80000 + ((item.item_num - 31) % 10) * 80000
            END
            WHEN 4 THEN 120000 + ((item.item_num - 1) % 10) * 80000
            WHEN 5 THEN 120000 + ((item.item_num - 1) % 10) * 80000
            WHEN 6 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 10 THEN 350000 + ((item.item_num - 1) % 10) * 250000
                WHEN item.item_num BETWEEN 11 AND 15 THEN 1500000 + ((item.item_num - 11) % 5) * 1500000
                WHEN item.item_num BETWEEN 16 AND 20 THEN 1000000 + ((item.item_num - 16) % 5) * 1250000
                WHEN item.item_num BETWEEN 21 AND 25 THEN 4000000 + ((item.item_num - 21) % 5) * 3000000
                WHEN item.item_num BETWEEN 26 AND 30 THEN 250000 + ((item.item_num - 26) % 5) * 300000
                ELSE 700000 + ((item.item_num - 31) % 10) * 450000
            END
            WHEN 7 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 10 THEN 120000 + ((item.item_num - 1) % 10) * 50000
                WHEN item.item_num BETWEEN 11 AND 20 THEN 400000 + ((item.item_num - 11) % 10) * 350000
                WHEN item.item_num BETWEEN 21 AND 30 THEN 150000 + ((item.item_num - 21) % 10) * 140000
                ELSE 250000 + ((item.item_num - 31) % 10) * 220000
            END
            WHEN 8 THEN CASE
                WHEN item.item_num BETWEEN 1 AND 8 THEN 800000 + ((item.item_num - 1) % 8) * 400000
                WHEN item.item_num BETWEEN 9 AND 20 THEN 150000 + ((item.item_num - 9) % 12) * 100000
                WHEN item.item_num BETWEEN 21 AND 25 THEN 150000 + ((item.item_num - 21) % 5) * 180000
                ELSE 180000 + ((item.item_num - 26) % 15) * 160000
            END
            WHEN 9 THEN 65000 + ((item.item_num - 1) % 10) * 45000
            ELSE 25000 + ((item.item_num - 1) % 10) * 12000
        END::numeric(18,2) AS base_price
    FROM catalog_groups g
    CROSS JOIN LATERAL unnest(g.names) WITH ORDINALITY AS item(name, item_num)
)
SELECT
    product_num,
    group_num,
    ('00000006-0000-0000-0007-' || lpad(product_num::text, 12, '0'))::uuid AS product_id,
    ('00000003-0000-0000-0004-' || lpad(shop_num::text, 12, '0'))::uuid AS shop_id,
    category_id,
    brand_id,
    product_name,
    'demo-catalog-' || lpad(product_num::text, 4, '0') AS product_slug,
    product_name || '. ' || description AS product_description,
    base_price
FROM expanded;

INSERT INTO products (
    id, shop_id, category_id, brand_id, name, slug, description, status,
    published_at, created_at, updated_at
)
SELECT
    product_id, shop_id, category_id, brand_id, product_name, product_slug,
    product_description, 'approved', NOW() - INTERVAL '7 days',
    NOW() - INTERVAL '14 days', NOW() - INTERVAL '7 days'
FROM _demo_catalog_seed
ON CONFLICT (id) DO NOTHING;

CREATE TEMP TABLE _demo_catalog_variants ON COMMIT DROP AS
SELECT
    s.product_num,
    s.group_num,
    s.product_id,
    v.variant_num,
    ('00000006-0000-0000-0009-' || lpad((s.product_num * 2 - 2 + v.variant_num)::text, 12, '0'))::uuid AS variant_id,
    'DEMO-CATALOG-' || lpad(s.product_num::text, 4, '0') || '-' || v.variant_num AS sku,
    (s.base_price + CASE WHEN v.variant_num = 2 AND s.group_num IN (1,2,3,6,8) THEN 20000 ELSE 0 END)::numeric(18,2) AS price,
    CASE s.group_num
        WHEN 1 THEN json_build_object('mau_sac', CASE v.variant_num WHEN 1 THEN 'Đen' ELSE 'Xanh navy' END, 'phan_loai', 'Điện thoại và phụ kiện')
        WHEN 2 THEN json_build_object('cau_hinh', CASE v.variant_num WHEN 1 THEN 'Tiêu chuẩn' ELSE 'Nâng cấp' END, 'mau_sac', CASE v.variant_num WHEN 1 THEN 'Bạc' ELSE 'Xám' END)
        WHEN 3 THEN json_build_object('mau_sac', CASE v.variant_num WHEN 1 THEN 'Đen' ELSE 'Trắng' END, 'ket_noi', 'Bluetooth')
        WHEN 4 THEN json_build_object('kich_co', CASE v.variant_num WHEN 1 THEN 'S-M' ELSE 'L-XL' END, 'mau_sac', 'Trung tính')
        WHEN 5 THEN json_build_object('kich_co', CASE v.variant_num WHEN 1 THEN 'S-M' ELSE 'L-XL' END, 'mau_sac', 'Trung tính')
        WHEN 6 THEN json_build_object('phan_loai', CASE v.variant_num WHEN 1 THEN 'Bản tiêu chuẩn' ELSE 'Bản dung tích lớn' END, 'mau_sac', CASE v.variant_num WHEN 1 THEN 'Trắng' ELSE 'Đen' END)
        WHEN 7 THEN json_build_object('kich_thuoc', CASE v.variant_num WHEN 1 THEN 'Nhỏ' ELSE 'Lớn' END, 'mau_sac', 'Tự nhiên')
        WHEN 8 THEN json_build_object('kich_co', CASE v.variant_num WHEN 1 THEN '38-40' ELSE '41-43' END, 'mau_sac', 'Đen')
        WHEN 9 THEN json_build_object('dung_tich', CASE v.variant_num WHEN 1 THEN '30-50 ml' ELSE '100-200 ml' END, 'phan_loai', CASE v.variant_num WHEN 1 THEN 'Cá nhân' ELSE 'Tiết kiệm' END)
        ELSE json_build_object('quy_cach', CASE v.variant_num WHEN 1 THEN 'Một sản phẩm' ELSE 'Bộ hoặc phiên bản mở rộng' END, 'ngon_ngu', 'Tiếng Việt')
    END AS attributes
FROM _demo_catalog_seed s
CROSS JOIN (VALUES (1), (2)) AS v(variant_num);

INSERT INTO product_variants (id, product_id, sku, price, attributes, is_active)
SELECT variant_id, product_id, sku, price, attributes, TRUE
FROM _demo_catalog_variants
ON CONFLICT (id) DO NOTHING;

INSERT INTO product_images (id, product_id, variant_id, url, sort_order)
SELECT
    ('00000006-0000-0000-0010-' || lpad(product_num::text, 12, '0'))::uuid,
    product_id,
    ('00000006-0000-0000-0009-' || lpad((product_num * 2 - 1)::text, 12, '0'))::uuid,
    CASE group_num
        WHEN 1 THEN 'https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?auto=format&fit=crop&w=800&q=80'
        WHEN 2 THEN 'https://images.unsplash.com/photo-1496181133206-80ce9b88a853?auto=format&fit=crop&w=800&q=80'
        WHEN 3 THEN 'https://images.unsplash.com/photo-1505740420928-5e560c06d30e?auto=format&fit=crop&w=800&q=80'
        WHEN 4 THEN 'https://images.unsplash.com/photo-1521572163474-6864f9cf17ab?auto=format&fit=crop&w=800&q=80'
        WHEN 5 THEN 'https://images.unsplash.com/photo-1483985988355-763728e1935b?auto=format&fit=crop&w=800&q=80'
        WHEN 6 THEN 'https://images.unsplash.com/photo-1556911220-e15b29be8c8f?auto=format&fit=crop&w=800&q=80'
        WHEN 7 THEN 'https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=800&q=80'
        WHEN 8 THEN 'https://images.unsplash.com/photo-1542291026-7eec264c27ff?auto=format&fit=crop&w=800&q=80'
        WHEN 9 THEN 'https://images.unsplash.com/photo-1612817288484-6f916006741a?auto=format&fit=crop&w=800&q=80'
        ELSE 'https://images.unsplash.com/photo-1544947950-fa07a98d237f?auto=format&fit=crop&w=800&q=80'
    END,
    0
FROM _demo_catalog_seed
ON CONFLICT (id) DO UPDATE SET url = EXCLUDED.url
WHERE product_images.product_id = EXCLUDED.product_id
  AND product_images.variant_id = EXCLUDED.variant_id;

INSERT INTO inventories (
    id, variant_id, quantity_on_hand, quantity_reserved, created_at, updated_at
)
SELECT
    ('00000006-0000-0000-0011-' || lpad((product_num * 2 - 2 + variant_num)::text, 12, '0'))::uuid,
    variant_id,
    20 + (product_num % 41),
    0,
    NOW() - INTERVAL '14 days',
    NOW() - INTERVAL '7 days'
FROM _demo_catalog_variants
ON CONFLICT (variant_id) DO NOTHING;

DO $$
BEGIN
    IF (SELECT COUNT(*) FROM _demo_catalog_seed) <> 400 THEN
        RAISE EXCEPTION 'Demo catalog seed definition must contain exactly 400 products';
    END IF;
    IF (SELECT COUNT(*) FROM products p JOIN _demo_catalog_seed s ON s.product_id = p.id AND p.slug = s.product_slug) <> 400 THEN
        RAISE EXCEPTION 'Demo catalog seed did not create or match all 400 products';
    END IF;
    IF (SELECT COUNT(*) FROM product_variants v JOIN _demo_catalog_variants s ON s.variant_id = v.id AND s.product_id = v.product_id) <> 800 THEN
        RAISE EXCEPTION 'Demo catalog seed did not create or match all 800 variants';
    END IF;
    IF (SELECT COUNT(*) FROM product_images i JOIN _demo_catalog_seed s ON s.product_id = i.product_id) <> 400 THEN
        RAISE EXCEPTION 'Demo catalog seed did not create all 400 product images';
    END IF;
    IF (SELECT COUNT(*) FROM inventories i JOIN _demo_catalog_variants s ON s.variant_id = i.variant_id) <> 800 THEN
        RAISE EXCEPTION 'Demo catalog seed did not create inventory for all 800 variants';
    END IF;
END $$;

COMMIT;
