---
chapters:
  - "Sản xuất theo mẻ"
lessons:
  - "Thực hành truy một thay đổi kỹ thuật từ phê duyệt đến BOM, lệnh đang chạy và bằng chứng áp dụng đúng phiên bản"
  - "Cấp phát vật tư thủ công hoặc backflush và điều kiện kiểm soát"
  - "Xử lý phế phẩm, hao hụt, làm lại và vật tư thay thế"
  - "Nhập kho bán thành phẩm hoặc thành phẩm và theo dõi sản xuất dở dang"
  - "Đóng lệnh, tính chênh lệch và phân tích tác động đến dở dang hoặc giá thành"
  - "Tính lại nhu cầu và biên lợi nhuận khi khách sửa cấu hình sau khi lệnh lắp ráp đã phát hành"
  - "Theo dõi tồn dành riêng cho từng dòng đơn bán và phần còn phải giao khi lắp ráp theo đơn"
  - "Tính lãi gộp theo dòng đơn sau khi đổi cấu hình, giao từng phần và ghi nhận đủ chi phí"
  - "Truy xuất lô vật tư đến lệnh sản xuất, thành phẩm và khách hàng nhận"
  - "Mở hồ sơ thu hồi lô hàng lỗi và truy chứng từ để xác định hàng tồn cần cách ly cùng khách hàng đã nhận hàng"
  - "Cách ly hàng tồn và tiếp nhận từng đợt hàng thu hồi theo lô thành phẩm và phiếu giao gốc"
  - "Đối chiếu số đã giao, đã thu hồi và còn ở khách trước khi đóng hồ sơ hoặc ghi giảm công nợ"
  - "Lập lịch bảo dưỡng theo ngày hoặc số giờ máy và xác định công việc đến hạn"
  - "Đặt trước, xuất dùng và hoàn trả phụ tùng theo từng lệnh bảo trì"
  - "Nghiệm thu giờ công nội bộ và dịch vụ sửa chữa thuê ngoài trên cùng một lệnh"
  - "Đối chiếu thời gian ngừng máy theo nhật ký sản xuất với thời gian thực hiện lệnh"
  - "Đóng kỹ thuật, quyết toán chi phí và xử lý hóa đơn nhà thầu đến sau khi đóng lệnh"
  - "Theo dõi sản xuất thành phẩm từ nhu cầu đến vật tư, công đoạn và giá thành"
  - "Dự án nhà máy có thay đổi BOM, lệnh dở dang, tái kiểm lô và quyết toán chi phí"
---
# NM-06 · Lệnh sản xuất, chất lượng và chi phí nhà máy

Dữ liệu giả lập của nhà máy NM01, tháng 06/2026, giờ Việt Nam. Các nhánh lắp ráp, phối trộn, lập lịch và bảo trì được kiểm tra riêng. Không cộng chi phí bảo trì vào lệnh đã chốt giá thành. Bỏ qua thuế. Mọi mã là định danh dùng trong bài tập.

## Lắp ráp và đối chiếu lô

Lệnh MO-06 phát hành 14/06 cho 100 bộ V6. BOM B1 có hiệu lực đến hết 14/06, mỗi bộ dùng một thân và hai vòng G1. B2 thay hai vòng G1 bằng hai vòng G2 từ 15/06, áp dụng cho lệnh mới. MO-06 giữ B1 theo phê duyệt EC-06 ký ngày 13/06. Lệnh đối chứng MO-07 phát hành ngày 15/06 cho 10 bộ mới dùng B2, cần 10 thân và 20 vòng G2. MO-07 chỉ dùng để kiểm tra phiên bản trên bản sao, không cấp phát từ kho của MO-06. Thân giá 50.000 đồng, vòng G1 giá 5.000 đồng. Dự trữ ban đầu 105 thân và 220 vòng G1. Không có giao dịch khác.

| Mốc | Ghi nhận trên MO-06 |
|---|---|
| 14/06 | Cấp 100 thân, 200 vòng lô G-14. Phát sinh 1.000.000 đồng nhân công và 500.000 đồng chi phí chung. |
| 15/06 | 90 bộ đạt, 6 bộ chờ làm lại và 4 bộ loại. Cả 100 bộ đã qua công đoạn lắp ráp. |
| 16/06 | Cấp thêm 6 vòng G1 lô G-16 thay 6 vòng cũ, mỗi bộ làm lại thay một vòng. Chi phí nhân công làm lại 120.000 đồng. |
| 17/06 | Tái kiểm 5 đạt, 1 loại. Toàn bộ 95 bộ tốt được nhập kho. Xuất 30 bộ từ nhóm đạt lần đầu cho KH-06 theo PX-06. |

- Tại mốc 15/06, 6 bộ còn dở dang. Theo dõi riêng 90 bộ đã hoàn tất đang chờ nhập kho. Bài tính giản lược định giá phần dở dang theo vật tư đã cấp, 6 × 60.000 = 360.000 đồng. Đây là giả định kiểm thử, không phải quy tắc WIP mặc định của SAP. Không cộng lại 360.000 vào chi phí cả lệnh.
- Kết thúc còn 5 thân và 14 vòng trong kho vật tư. 206 vòng đã xuất gồm 190 trên sản phẩm đạt, 10 trên hàng phế và 6 tháo bỏ. 95 bộ tốt, 5 bộ phế, dở dang bằng 0, tồn thành phẩm 65. Nếu G-16 lỗi, khoanh vùng 5 bộ tốt vẫn còn trong kho và 1 bộ loại, không thu hồi 30 bộ đã xuất.
- Tổng chi phí lệnh 5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000 = 7.650.000 đồng. Giá nhập tiêu chuẩn 75.000 đồng/bộ, nhập 7.125.000, chênh lệch bất lợi 525.000 trước quyết toán. Chưa phân bổ chênh lệch vào giá vốn. Chỉ tính chi phí làm lại một lần. Xác nhận làm lại CF-16 của MO-06 do MES ghi lúc 14:00 ngày 16/06, tới ERP lúc 14:20 và lặp lại lúc 14:25. Ghi nhận một lần 6 bộ đã làm lại, 6 vòng thay và 120.000 đồng công. Phiếu cấp 6 vòng đã ghi riêng phải được đối chiếu theo tham chiếu, không xuất tiếp khi nhận CF-16. Sáu bộ chờ tái kiểm tới 17/06, chưa phải thành phẩm nhập thêm.

Tồn 65 bộ theo giá chuẩn là 4.875.000, giá vốn xuất 30 bộ là 2.250.000. Trong bài thử quyết toán, chuyển đủ 525.000 sang đối tượng nhận chênh lệch đã duyệt, số dư lệnh về 0. Đối chiếu tồn và giá vốn với giá nhập trước khi xem báo cáo phân bổ tiếp theo. Trong bản sao kiểm thử thiếu vật tư, chỉ có 190 vòng khi phát hành, còn thiếu 10 cho kế hoạch ban đầu. Bổ sung 16 vòng trước khi cấp phát để đáp ứng cả 6 vòng làm lại, tồn G1 cuối bằng 0.

## Truy xuất và thu hồi từ khách hàng

Khôi phục trạng thái cuối MO-06 trước mỗi nhánh. Gắn mã TP-14 cho 90 bộ đạt lần đầu và TP-16 cho 5 bộ đạt sau làm lại. PX-06 đã xuất 30 bộ từ TP-14, trong kho còn 60 bộ TP-14 và 5 bộ TP-16.

- Nếu chỉ G-16 lỗi, giữ 5 bộ TP-16 và truy hồ sơ 1 bộ đã loại. Không có TP-16 trong PX-06.
- Nếu lỗi riêng ở công đoạn đóng gói của TP-14, lệnh thu hồi TH-14 bao phủ cả 90 bộ TP-14. Cách ly 60 bộ còn trong kho. KH-06 trả 18 bộ ngày 19/06 theo RT-14A và 12 bộ ngày 21/06 theo RT-14B. Sau đợt đầu có 78 bộ bị cách ly và 12 bộ tại khách. Cuối đợt hai có 90 bộ bị cách ly, 5 bộ TP-16 khả dụng và 0 bộ lỗi tại khách. Quét lại RT-14A không tăng số thu hồi. Chỉ đóng hồ sơ sau khi kiểm tra đủ số lượng và quyết định xử lý.
- Riêng nhánh thu hồi, giá bán 110.000 đồng/bộ. Hóa đơn INV-14 cho 30 bộ trị giá 3.300.000 đồng, chưa được thanh toán. Chỉ lập chứng từ giảm sau khi nhận hàng. Giảm 1.980.000 theo RT-14A, còn phải thu 1.320.000. Giảm tiếp 1.320.000 theo RT-14B, công nợ về 0. Không phát sinh hoàn tiền.

Trong phép thử đầu vào độc lập, nhận 100 vòng của NCC-06 vào lô IQ-06, 92 đạt và 8 không đạt. Trả 8 theo phiếu RTV-06 trước khi ghi hóa đơn. Đóng phần còn thiếu với sự đồng ý của bên mua, chỉ chấp nhận 92 vòng giá 5.000 đồng mỗi vòng, tổng 460.000 đồng. Không cộng lượng nhận này vào G-14 hoặc G-16.

## Lắp ráp theo đơn bán

Tách tình huống này khỏi MO-06. Đơn SO-M6 của KH-M có hai dòng, mỗi dòng gắn với một lệnh và một phần tồn riêng. Mọi số dưới đây là đồng, không thuế. Dùng sản lượng đạt, không có phế hoặc chênh lệch giá. Giá vốn mẫu bằng chi phí của số đã giao. Ghi doanh thu khi giao và lập hóa đơn cùng ngày.

| Dòng | Lệnh | Số bộ | Đơn giá bán | Chi phí ban đầu mỗi bộ | Chi phí cuối mỗi bộ |
|---|---|---:|---:|---:|---:|
| 10 | MO-M10 | 10 | 150.000 | 90.000 | 100.000 |
| 20 | MO-M20 | 5 | 140.000 | 80.000 | 80.000 |

Sau khi phát hành, khách duyệt bổ sung 1 linh kiện X giá 10.000 đồng cho từng bộ dòng 10, giá bán giữ nguyên. Cần thêm 10 X, đã có 6. Khách đề nghị chuyển hạn giao đủ từ 26/06 lên 24/06. Bốn X còn lại chỉ về ngày 25/06. Hai bên chấp thuận giao 6 bộ ngày 24/06 và 4 bộ ngày 25/06. Hàng của dòng 20 đã đủ 5 bộ từ ngày 23/06, giao hết ngày 25/06. Thử lấy 4 bộ của dòng 20 để hoàn tất dòng 10 vào 24/06 phải bị từ chối, lưu bằng chứng về dòng đơn và tồn được phép xuất.

- Hết 24/06, dòng 10 đã giao 6, còn phải sản xuất 4, doanh thu 900.000, giá vốn 600.000. Tồn dành cho dòng 20 vẫn là 5 bộ, giá trị 400.000.
- Hết 25/06, dòng 10 có doanh thu 1.500.000, giá vốn 1.000.000 và lãi gộp 500.000, giảm 100.000 so với dự toán. Dòng 20 lần lượt là 700.000, 400.000 và 300.000. Tổng doanh thu 2.200.000, giá vốn 1.400.000, lãi gộp 800.000. Tồn riêng và lượng còn phải giao của cả hai dòng bằng 0.
- Trên SAP, ghi rõ chiến lược và cách định giá tồn theo đơn được hệ thống thử hỗ trợ. Truy từng dòng đơn qua lệnh, chứng từ nhập xuất, billing và đối tượng nhận chi phí. Không cộng lại chi phí đã chuyển vào giá vốn.

## Mẻ phối trộn ME-20

Công thức chuẩn cho 1.000 kg dùng 200 kg nguyên liệu nồng độ 50% và 800 kg nước. Nguyên liệu thực tế lô NL-40 chỉ đạt 40%. Cần giữ 100 kg hoạt chất, dùng 250 kg NL-40 và 750 kg nước. Bồn giới hạn 1.000 kg. Ngày 20/06, NL-40 còn hạn đến 30/06 và đã đạt kiểm nghiệm. Loại lô NL-39 hết hạn 19/06 và lô NL-41 chưa được duyệt. Dùng công thức CT-02 có hiệu lực từ 18/06. Phiếu cân nguyên liệu 250.000 g tương đương 250 kg. Giữ bản tính trước phát hành và so với lượng thực cân.

| Đầu ra | Lượng | Cách kiểm tra |
|---|---:|---|
| Đồng sản phẩm SP-A | 600 kg | Lô A1 đạt 400 kg, A2 chờ kiểm 200 kg. |
| Đồng sản phẩm SP-B | 300 kg | Lô B1 đạt cả 300 kg. |
| Phụ phẩm PP-20 | 60 kg | Giá trị thu hồi 10.000 đồng/kg. |
| Hao hụt | 40 kg | Ghi nhận riêng, không nhập kho. |

Chi phí chung của mẻ 12.600.000 đồng. Ghi giảm 600.000 cho phụ phẩm. Phân bổ 12.000.000 còn lại theo trọng số đã duyệt 3 phần cho A và 1 phần cho B. A nhận 9.000.000, tương ứng 15.000 đồng/kg. B nhận 3.000.000, tương ứng 10.000 đồng/kg. Khi đổi trọng số thử sang 2 phần và 1 phần, A nhận 8.000.000 và B nhận 4.000.000, tổng không đổi. Dùng số lượng đã sản xuất để phân bổ ngay cả khi A2 còn chờ kiểm theo giả định mẫu.

Bỏ phiếu nhập PP-20 để tạo lỗi. Lúc này chỉ giải thích được 940 kg kể cả hao hụt và còn thiếu khoản giảm chi phí 600.000. Nạp bù đúng phiếu, không tăng lượng A hoặc B. Trước khi QM giải phóng A2, đồng sản phẩm khả dụng là 700 kg. Khi A2 đạt kiểm tra, tổng đồng sản phẩm khả dụng tăng lên 900 kg. Thử phối 50 kg A1 và 30 kg A2 thành 80 kg A3, ghi cả hai lô cha. Lúc này còn 350 kg A1 và 170 kg A2. Trong nhánh nhập nhầm 200 kg vào A1 thay A2, đảo đúng phiếu sai trước khi ghi lại vào A2 và đối chiếu tổng 600 kg SP-A.

## Nhật ký kho thành phẩm

Trong ca chính ngày 17/06, tác vụ IN-06 bắt đầu 08:00, xác nhận nhập 95 bộ lúc 08:30. Tác vụ lấy hàng PK-06 cho PX-06 bắt đầu 09:00 và kết thúc 09:15 với 30 bộ. Tác vụ xuất GI-06 bắt đầu 09:20 và kết thúc 09:30 với 30 bộ. Một lần xác nhận lặp PK-06 lúc 09:16 không tăng lượng. Tốc độ từng tác vụ tính trên thời gian thực hiện riêng lần lượt là 190, 120 và 180 bộ/giờ. Không cộng cả ba số lượng để tính sản lượng sản xuất.

## Lập lịch hữu hạn và bảo trì

Ngày 22/06, MX-01 có một ca 08:00–17:00, dừng bảo trì 12:00–13:00, không chạy song song. Lệnh A cần 4 giờ, hạn 12:00. Lệnh B cần 3 giờ, hạn 17:00. Đổi sản phẩm mất 1 giờ liên tục. Máy sẵn sàng cho cả hai lúc đầu, mỗi công đoạn phải chạy liên tục. A 08:00–12:00, đổi sản phẩm 13:00–14:00, B 14:00–17:00 là lịch đạt. Đảo thứ tự khiến A trễ. Nếu dừng thêm 30 phút sau 13:00, B kết thúc sớm nhất 17:30 khi được duyệt tăng ca. Nếu không được duyệt, chuyển B sang ca khả dụng tiếp theo và báo lại ngày giao.

Nếu A đã cố định, không được chèn lệnh gấp 60 phút vào 08:00–12:00. Lịch hiện tại không còn giờ trống, cần xin thêm công suất hoặc thương lượng lại hạn.

Thiết bị EQ-01 tại vị trí FL-01 có mốc bảo dưỡng 2.000 giờ, lần đo trước 1.995. Số đo 2.001 lúc 16:00 ngày 21/06 được nhập bù lúc 08:00 ngày 22/06. Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995, lượt 08:15 ngày 22/06 thấy đã đến hạn. Bố trí việc bảo trì vào khoảng dừng đã duyệt 12:00–13:00 ngày 22/06. Phân biệt giờ đo, giờ ghi hệ thống và thời điểm kiểm tra điều kiện gọi lệnh. Từ thông báo BT-22, lệnh PM-22 đặt trước và xuất 2 phụ tùng giá 150.000 đồng/chiếc rồi trả 1. Công nội bộ 1,5 giờ × 200.000 đồng, gồm 30 phút chuẩn bị ngoài giờ dừng máy. Dịch vụ 250.000 đồng được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ. Tổng quyết toán về CC-01 là 700.000 đồng, gồm 150.000 vật tư, 300.000 công và 250.000 dịch vụ. Nếu đã ghi chi phí khi nghiệm thu thì hóa đơn khớp không được làm tăng chi phí lần nữa.
