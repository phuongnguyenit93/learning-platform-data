# Kế hoạch sản xuất, thiếu vật tư, nhập thành phẩm và chi phí thực tế

## 1. Mục tiêu kiểm thử liên phòng ban

Trong dự án **ERP_IMPLEMENTATION**, một lệnh sản xuất đi qua nhiều bộ phận và phân hệ: kế hoạch sản xuất xác định nhu cầu và phiên bản BOM; kho kiểm tra, cấp phát và ghi nhận hoàn trả vật tư; MES ghi nhận tiến độ, sản lượng và làm lại; quản lý chất lượng quyết định đạt/không đạt; kho thành phẩm nhập hàng tốt; kế toán quản trị tập hợp chi phí, tính giá thành và quyết toán lệnh.

Kiểm thử riêng từng màn hình hoặc từng phân hệ không chứng minh được quy trình đầu-cuối hoạt động đúng. Một lệnh có thể được phát hành đúng nhưng dùng sai phiên bản BOM; kho có thể cấp phát đủ nhưng MES gửi xác nhận làm lại hai lần; QM có thể ghi nhận đạt nhưng kho chưa nhập thành phẩm; hoặc sản lượng nhập kho đúng nhưng chi phí thực tế bị tính trùng.

**Kiểm thử liên phòng ban** là việc chạy một kịch bản nghiệp vụ xuyên suốt các vai trò, hệ thống và phân hệ có liên quan, xác minh dữ liệu, trạng thái, chứng từ và số liệu được chuyển đúng qua từng bước. Với bài học này, phạm vi tập trung vào lập kế hoạch sản xuất, kiểm tra thiếu vật tư, cấp phát, ghi nhận sản xuất/làm lại, kiểm tra chất lượng, nhập thành phẩm và đối chiếu chi phí thực tế.

Sau bài học, người học có thể:

1. Xây dựng kịch bản kiểm thử từ nhu cầu sản xuất tới quyết toán lệnh.
2. Xác nhận BOM và phiên bản hiệu lực theo ngày phát hành lệnh.
3. Kiểm tra khả năng đáp ứng vật tư, shortage và cấp phát theo lô.
4. Đối chiếu tiến độ MES, sản lượng đạt, phế phẩm, WIP và làm lại.
5. Kiểm soát việc nhập thành phẩm và xuất hàng sau nhập.
6. Đối chiếu chi phí thực tế, giá nhập chuẩn, chênh lệch và quyết toán.
7. Phân công owner hai phía, thu thập bằng chứng và xác định tiêu chí pass/fail.

## 2. Xác định phạm vi và luồng nghiệp vụ

### 2.1. Các bộ phận tham gia

| Bộ phận/phân hệ | Trách nhiệm trong kịch bản | Dữ liệu cần xác minh |
|---|---|---|
| Kế hoạch sản xuất (PP) | Tạo, kiểm tra và phát hành lệnh; xác định ngày, số lượng, BOM và lịch. | Production order, planned quantity, BOM version, requirement date. |
| Quản lý vật tư (MM) | Kiểm tra tồn, nhu cầu, lô và khả năng cấp phát. | Material requirement, stock, reservation, goods issue/return. |
| Kho nguyên liệu | Cấp phát đúng vật tư, số lượng và batch. | Material document, batch/lot, storage location, movement quantity. |
| MES | Ghi nhận công đoạn, sản lượng, phế phẩm, làm lại và thời điểm sự kiện. | Operation confirmation, good/scrap/rework quantity, event ID. |
| Quản lý chất lượng (QM) | Kiểm tra và quyết định sử dụng, cách ly hoặc loại bỏ. | Inspection lot, usage decision, defect/rework disposition. |
| Kho thành phẩm | Nhập thành phẩm đạt, quản lý lô và xuất giao. | Goods receipt, finished-goods batch, stock balance, delivery issue. |
| Kế toán quản trị (CO) | Tập hợp chi phí, so giá chuẩn/thực tế và quyết toán. | Actual cost, standard receipt value, variance, settlement receiver. |
| Kế toán tài chính (FI) | Đối chiếu tài khoản tồn kho, WIP, giá vốn và chênh lệch theo cấu hình. | Journal, inventory account, production order balance. |
| Bán hàng/giao nhận | Tiêu thụ thành phẩm đã được nhập và được phép xuất. | Delivery, goods issue, customer reference, shipped quantity. |

Một nhóm có thể đảm nhiệm nhiều vai trò, nhưng test case phải chỉ rõ ai thực hiện, ai xác nhận và ai phê duyệt. Không dùng một chữ ký chung để thay thế xác nhận của kho, chất lượng và kế toán.

### 2.2. Luồng đầu-cuối

~~~text
Nhu cầu / kế hoạch
       |
       v
Kiểm tra BOM, routing và ngày hiệu lực
       |
       v
Kiểm tra khả dụng vật tư và shortage
       |
       v
Phát hành lệnh sản xuất
       |
       v
Cấp phát vật tư -> MES xác nhận công đoạn/sản lượng
       |                         |
       |                         v
       |                  Phế phẩm / làm lại
       |                         |
       v                         v
Đối chiếu vật tư <- QM kiểm tra và quyết định
       |
       v
Nhập kho thành phẩm đạt
       |
       v
Xuất giao theo yêu cầu hợp lệ
       |
       v
Tập hợp chi phí -> đối chiếu giá thành -> quyết toán lệnh
~~~

Mỗi bước tạo ra trạng thái hoặc chứng từ có thể truy vết. Kiểm thử cần xác minh cả dữ liệu gửi đi, dữ liệu nhận về và tác động sau cùng lên tồn kho, WIP, thành phẩm và chi phí.

### 2.3. Phân biệt trạng thái

- Lệnh được tạo không đồng nghĩa lệnh đã phát hành.
- Vật tư được dự trữ không đồng nghĩa vật tư đã cấp phát.
- MES xác nhận sản lượng không đồng nghĩa thành phẩm đã được QM giải phóng.
- Sản phẩm đạt ở công đoạn không đồng nghĩa đã nhập kho.
- Goods receipt không đồng nghĩa đã giao khách.
- Chi phí được tập hợp không đồng nghĩa lệnh đã quyết toán.

Test case phải xác định rõ trạng thái cần đạt tại từng điểm kiểm soát.

## 3. Thiết kế dữ liệu kiểm thử NM-06

Tình huống dùng dữ liệu giả lập nhà máy NM01 trong tháng 06/2026, giờ Việt Nam. Các mã là định danh trong bài tập. Bỏ qua thuế. Nhánh chính của bài là lệnh lắp ráp MO-06. Các phép thử MO-07 và thiếu vật tư dùng bản sao độc lập, không lấy vật tư hoặc cộng sản lượng vào ca chính.

### 3.1. Lệnh MO-06 và BOM

| Thuộc tính | Giá trị |
|---|---|
| Nhà máy | NM01 |
| Lệnh | MO-06 |
| Ngày phát hành | 14/06/2026 |
| Sản lượng kế hoạch | 100 bộ V6 |
| BOM được dùng | B1 |
| Phê duyệt ngoại lệ | EC-06 ký ngày 13/06 |
| Hiệu lực B1 | Đến hết 14/06 |
| BOM mới B2 | Từ 15/06, thay hai vòng G1 bằng hai vòng G2 cho lệnh mới |

MO-06 được phát hành ngày 14/06 và giữ BOM B1 theo phê duyệt EC-06. Không tự chuyển MO-06 sang B2 chỉ vì sản xuất còn tiếp tục sau ngày 15/06. Lệnh đối chứng MO-07 phát hành ngày 15/06 cho 10 bộ mới dùng B2, cần 10 thân và 20 vòng G2. MO-07 chỉ dùng để kiểm tra chọn phiên bản trên bản sao; không cấp phát từ kho của MO-06.

### 3.2. Vật tư và đơn giá

| Vật tư | Tồn ban đầu | Đơn giá | Nhu cầu/cấp phát MO-06 |
|---|---:|---:|---:|
| Thân | 105 | 50.000 đồng | 100 |
| Vòng G1 | 220 | 5.000 đồng | 200 ban đầu + 6 thay thế |

Mỗi bộ V6 theo BOM B1 cần một thân và hai vòng G1. Tổng số vòng G1 được xuất trong ca chính là 206: 200 vòng ban đầu và 6 vòng thay thế cho công đoạn làm lại. Không có giao dịch vật tư khác.

### 3.3. Các mốc sản xuất

| Ngày | Sự kiện |
|---|---|
| 14/06 | Cấp 100 thân và 200 vòng lô G-14; phát sinh 1.000.000 đồng nhân công và 500.000 đồng chi phí chung. |
| 15/06 | 90 bộ đạt, 6 bộ chờ làm lại và 4 bộ loại; cả 100 bộ đã qua công đoạn lắp ráp. |
| 16/06 | Cấp thêm 6 vòng G1 lô G-16 để thay 6 vòng cũ, mỗi bộ làm lại thay một vòng; phát sinh 120.000 đồng nhân công làm lại. |
| 17/06 | Tái kiểm 5 bộ đạt, 1 bộ loại; nhập kho 95 bộ tốt; xuất 30 bộ từ nhóm đạt lần đầu cho KH-06 theo PX-06. |

## 4. Kiểm thử chọn BOM và phiên bản hiệu lực

### 4.1. Mục tiêu

Đảm bảo lệnh sản xuất sử dụng đúng cấu trúc sản phẩm theo ngày hiệu lực và quyết định phê duyệt. Sai BOM làm sai nhu cầu vật tư, chi phí, lô truy xuất và kết quả kiểm thử shortage.

### 4.2. Các bước kiểm thử MO-06

1. Kiểm tra ngày phát hành MO-06 là 14/06/2026.
2. Kiểm tra B1 có hiệu lực đến hết 14/06 và có một thân, hai vòng G1 mỗi bộ.
3. Kiểm tra phê duyệt EC-06 ký ngày 13/06 cho phép MO-06 giữ B1.
4. Xác nhận planned quantity là 100 bộ V6.
5. So nhu cầu thành phần với 100 thân và 200 vòng G1.
6. Lưu BOM version, ngày hiệu lực và reference phê duyệt trong bằng chứng test.

### 4.3. Kiểm thử đối chứng MO-07

Trên bản sao kiểm thử độc lập, tạo MO-07 ngày 15/06 cho 10 bộ. Kết quả cần là B2, gồm 10 thân và 20 vòng G2. Xác nhận hệ thống chọn B2 cho lệnh mới theo ngày hiệu lực.

MO-07 không phải phần tiếp nối của MO-06. Không lấy 10 thân hoặc 20 vòng G2 từ kho của MO-06, không cộng sản lượng MO-07 vào 95 bộ tốt và không cộng chi phí của hai lệnh.

### 4.4. Tiêu chí pass/fail

| Kiểm tra | Pass | Fail |
|---|---|---|
| Phiên bản MO-06 | B1 theo EC-06 | Tự đổi sang B2 hoặc không có dấu vết phê duyệt |
| Nhu cầu MO-06 | 100 thân, 200 vòng G1 ban đầu | Nhu cầu tính theo G2 |
| MO-07 trên bản sao | B2, 10 thân và 20 vòng G2 | Vẫn dùng B1 hoặc lấy vật tư của MO-06 |
| Truy vết | Có BOM version và hiệu lực | Chỉ lưu mã BOM mà không có version/date |

## 5. Kiểm thử kế hoạch vật tư và tình huống thiếu vật tư

### 5.1. Kiểm tra khả dụng cho MO-06

Tại thời điểm phát hành, tồn ban đầu là 105 thân và 220 vòng G1. Nhu cầu ban đầu cho 100 bộ là 100 thân và 200 vòng G1. Vì vậy, ca chính đủ vật tư để bắt đầu và sau cấp phát ban đầu còn 5 thân, 20 vòng G1.

Sau đó, 6 vòng G1 lô G-16 được cấp để thay vòng cũ trong 6 bộ làm lại. Tổng vòng đã xuất thành 206 và tồn cuối còn 14. Tồn thân cuối là 5. Phải đối chiếu theo material document và lô, không chỉ nhìn số khả dụng hiện tại.

### 5.2. Phép thử thiếu vật tư trên bản sao độc lập

Trong bản sao kiểm thử, chỉ có 190 vòng G1 khi phát hành lệnh cho nhu cầu ban đầu 200 vòng. Hệ thống phải phát hiện thiếu 10 vòng và hiển thị:

- Nhu cầu ban đầu: 200 vòng.
- Tồn có thể cấp: 190 vòng.
- Thiếu: 10 vòng.

Trước khi cấp phát, bổ sung 16 vòng để đáp ứng cả 10 vòng thiếu ban đầu và 6 vòng dự kiến thay thế khi làm lại. Sau khi cấp đủ 206 vòng, tồn G1 cuối bằng 0.

Đây là phép thử trên bản sao. Không thay số tồn 220 vòng của ca chính bằng 190, không cộng 16 vòng bổ sung vào số liệu ca chính và không dùng kết quả shortage-copy để điều chỉnh kho NM-06.

### 5.3. Test case shortage

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| MAT-01 | Chạy availability với 105 thân, 220 G1. | Đủ 100 thân và 200 G1 cho nhu cầu ban đầu. |
| MAT-02 | Trên bản sao, đặt G1 khả dụng là 190. | Shortage 10 G1 được hiển thị trước phát hành/cấp phát theo cấu hình. |
| MAT-03 | Bổ sung 16 G1 vào bản sao. | Có đủ 206 G1 cho nhu cầu ban đầu và 6 vòng làm lại. |
| MAT-04 | Cấp phát theo lô G-14 và G-16. | Đúng số lượng, đúng lô, đúng lệnh và đúng tham chiếu. |
| MAT-05 | Thử cấp vượt nhu cầu hoặc cấp trùng phiếu. | Hệ thống cảnh báo/chặn theo cấu hình; không tạo tiêu hao kép. |

### 5.4. Kiểm soát lô và vật tư thay thế

G-14 là lô cấp ban đầu; G-16 là lô cấp thêm để thay vòng trong công đoạn làm lại. Cần lưu material document, batch, số lượng, ngày cấp và lệnh MO-06. Không gộp hai lô thành một dòng tổng làm mất khả năng truy xuất.

Nếu lô G-16 bị xác định lỗi, khoanh vùng 5 bộ tốt còn trong kho và 1 bộ bị loại theo tình huống. Không thu hồi 30 bộ đã giao theo PX-06 vì PX-06 chỉ xuất từ nhóm đạt lần đầu TP-14, không chứa TP-16.

## 6. Kiểm thử cấp phát, xác nhận MES và xử lý làm lại

### 6.1. Đối chiếu cấp phát vật tư

| Vật tư | Cấp ban đầu | Cấp thay thế | Tổng xuất | Tồn cuối |
|---|---:|---:|---:|---:|
| Thân | 100 | 0 | 100 | 5 |
| Vòng G1 | 200 | 6 | 206 | 14 |

Đối chiếu phương trình tồn:

~~~text
Tồn cuối = Tồn đầu + Nhập - Xuất
Thân: 105 - 100 = 5
Vòng G1: 220 - 206 = 14
~~~

Kiểm tra tổng 206 vòng được giải thích đầy đủ: 190 vòng nằm trên 95 bộ tốt, 10 vòng nằm trên 5 bộ phế và 6 vòng cũ đã tháo bỏ. Không coi 6 vòng thay thế là tiêu hao mới ngoài số 206; cũng không ghi lại phiếu cấp 6 vòng khi nhận xác nhận làm lại từ MES.

### 6.2. Trạng thái tại ngày 15/06

Sau công đoạn lắp ráp:

- 90 bộ đạt lần đầu.
- 6 bộ chờ làm lại.
- 4 bộ bị loại.
- 100 bộ đã qua công đoạn lắp ráp.

Theo giả định giản lược của bài, 6 bộ đang làm dở được theo dõi riêng theo vật tư đã cấp: 6 × 60.000 = 360.000 đồng. 90 bộ đã hoàn tất công đoạn nhưng đang chờ nhập kho cũng phải có trạng thái riêng. Không nhập cả 90 bộ này lần thứ hai nếu chúng đã được xác nhận hoàn thành ở MES; chỉ thực hiện goods receipt khi quy trình kho và QM cho phép.

Giá trị WIP 360.000 đồng là giả định kiểm thử của tình huống, không phải quy tắc WIP mặc định của SAP. Không cộng thêm 360.000 vào tổng chi phí lệnh khi đã tập hợp vật tư tương ứng.

### 6.3. Xác nhận làm lại CF-16 và chống ghi nhận lặp

MES ghi xác nhận làm lại CF-16 lúc 14:00 ngày 16/06; sự kiện tới ERP lúc 14:20 và được gửi lặp lúc 14:25. Hệ thống phải:

1. Nhận diện CF-16 bằng event ID/reference ổn định.
2. Liên kết sự kiện với MO-06 và 6 bộ cần làm lại.
3. Ghi nhận một lần 6 bộ đã làm lại, 6 vòng thay và 120.000 đồng công.
4. Nhận thông điệp lặp nhưng không tăng sản lượng làm lại, không tăng tiêu hao và không tăng chi phí lần thứ hai.
5. Đối chiếu phiếu cấp 6 vòng G-16 đã ghi riêng theo tham chiếu.
6. Không tạo phiếu xuất vật tư bổ sung khi xử lý CF-16 nếu phiếu cấp G-16 đã ghi nhận.

### 6.4. Tiêu chí pass/fail cho tích hợp MES

| Kiểm tra | Pass | Fail |
|---|---|---|
| Event identity | CF-16 được nhận diện duy nhất | Hai lần nhận tạo hai xác nhận |
| Sản lượng làm lại | 6 bộ được ghi nhận một lần | Tăng thành 12 bộ |
| Vật tư thay | 6 vòng G-16 được đối chiếu với phiếu cấp đã có | Tạo thêm phiếu xuất 6 vòng |
| Chi phí làm lại | 120.000 đồng một lần | 240.000 đồng do message replay |
| Trạng thái | 6 bộ chờ tái kiểm đến 17/06 | Tự chuyển thành thành phẩm trước QM |

## 7. Kiểm thử chất lượng và quyết định sử dụng

### 7.1. Tách trạng thái sản xuất và trạng thái chất lượng

MES có thể xác nhận đã hoàn tất công đoạn, nhưng QM vẫn phải quyết định sản phẩm đạt, chờ kiểm, cần làm lại hoặc loại bỏ. ERP không được tự coi mọi số lượng hoàn thành từ MES là hàng có thể nhập kho khả dụng.

Với MO-06:

- Ngày 15/06: 90 bộ đạt lần đầu; 6 bộ chờ làm lại; 4 bộ loại.
- Ngày 16/06: 6 bộ được làm lại, dùng 6 vòng G1 thay thế.
- Ngày 17/06: tái kiểm 5 bộ đạt, 1 bộ loại.
- Kết quả cuối: 95 bộ tốt, 5 bộ phế, WIP bằng 0.

### 7.2. Kiểm tra hồ sơ và quyết định QM

1. Xác nhận inspection lot hoặc hồ sơ kiểm tra gắn với MO-06 và đúng số lượng.
2. Kiểm tra 90 bộ đạt lần đầu được gắn lô TP-14.
3. Kiểm tra 6 bộ làm lại được giữ trạng thái chờ tái kiểm cho tới ngày 17/06.
4. Ghi quyết định 5 bộ đạt vào lô TP-16.
5. Ghi 1 bộ không đạt và chuyển sang scrap theo quy trình.
6. Xác nhận 4 bộ loại ban đầu và 1 bộ loại sau làm lại tạo thành tổng 5 bộ phế.
7. Đảm bảo chỉ 95 bộ đạt được phép nhập kho thành phẩm.

Không tự nhập kho 6 bộ chờ tái kiểm ngày 15/06. Không dùng trạng thái đạt của TP-14 để giải phóng TP-16. Mỗi lô phải có kết quả chất lượng và truy xuất riêng.

### 7.3. Truy xuất lô và kiểm soát lỗi

| Lô thành phẩm | Nguồn sản lượng | Kết quả | Vị trí cuối theo tình huống |
|---|---|---|---|
| TP-14 | 90 bộ đạt lần đầu | Đạt | 30 đã xuất theo PX-06; 60 còn trong kho |
| TP-16 | 6 bộ làm lại | 5 đạt, 1 loại | 5 còn trong kho; 1 bộ loại |

Nếu G-16 bị lỗi, phải khoanh vùng 5 bộ TP-16 còn trong kho và hồ sơ 1 bộ đã loại. Không đưa 30 bộ đã xuất theo PX-06 vào phạm vi thu hồi G-16 vì PX-06 chỉ xuất từ TP-14.

Nếu lỗi nằm riêng ở công đoạn đóng gói của TP-14, phạm vi thu hồi là toàn bộ 90 bộ TP-14. Đây là nhánh truy xuất độc lập, không cộng kết quả thu hồi vào ca sản xuất chính hoặc thay đổi số liệu giá thành MO-06.

## 8. Kiểm thử nhập kho thành phẩm và xuất giao

### 8.1. Nhập kho thành phẩm

Ngày 17/06, sau khi QM xác nhận:

- Nhập 90 bộ TP-14.
- Nhập 5 bộ TP-16.
- Tổng goods receipt: 95 bộ tốt.
- Không nhập 5 bộ phế.
- Không còn 6 bộ WIP.

Kiểm tra chứng từ nhập kho có tham chiếu MO-06, nhà máy NM01, kho/vị trí đích, batch TP-14/TP-16, số lượng, đơn vị và trạng thái QM. Số lượng nhập không được vượt số lượng được giải phóng.

### 8.2. Xuất giao theo PX-06

PX-06 xuất 30 bộ từ nhóm đạt lần đầu TP-14 cho KH-06. Kết quả:

| Lô | Nhập thành phẩm | Xuất theo PX-06 | Tồn cuối |
|---|---:|---:|---:|
| TP-14 | 90 | 30 | 60 |
| TP-16 | 5 | 0 | 5 |
| **Tổng** | **95** | **30** | **65** |

ERP phải ngăn xuất vượt tồn, xuất từ lô bị cách ly hoặc xuất hàng chưa có quyết định chất lượng phù hợp. Việc xuất 30 bộ phải tham chiếu đúng khách KH-06 và phiếu PX-06.

### 8.3. Đối chiếu tồn vật tư và thành phẩm

| Chỉ tiêu | Kết quả cuối |
|---|---:|
| Thân còn trong kho | 5 |
| Vòng G1 còn trong kho | 14 |
| Vòng G1 đã xuất | 206 |
| Bộ tốt nhập kho | 95 |
| Bộ phế | 5 |
| WIP | 0 |
| Thành phẩm đã xuất | 30 |
| Thành phẩm còn trong kho | 65 |

Đối chiếu số lượng với material document, production confirmation, QM usage decision, goods receipt và goods issue. Không cộng số lượng ở MES với số lượng đã nhập kho như hai lần sản xuất.

### 8.4. Test case kho thành phẩm

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| FG-01 | Nhập 90 TP-14 sau khi đạt QM. | Tồn TP-14 tăng 90. |
| FG-02 | Giữ 6 bộ chờ tái kiểm. | Không được nhập thành phẩm khả dụng. |
| FG-03 | Tái kiểm 5 đạt, 1 loại. | Chỉ 5 TP-16 được nhập. |
| FG-04 | Thử nhập 6 TP-16 trước quyết định QM. | Bị chặn hoặc giữ ở trạng thái kiểm tra theo cấu hình. |
| FG-05 | Xuất 30 bộ theo PX-06. | Trừ TP-14, còn 60 TP-14 và 5 TP-16. |
| FG-06 | Thử xuất từ lô bị cách ly hoặc vượt tồn. | Bị chặn và có log. |

## 9. Kiểm thử tập hợp chi phí thực tế

### 9.1. Các thành phần chi phí MO-06

| Thành phần | Cơ sở tính | Chi phí |
|---|---|---:|
| Thân | 100 × 50.000 | 5.000.000 |
| Vòng G1 | 206 × 5.000 | 1.030.000 |
| Nhân công ban đầu | Theo xác nhận ngày 14/06 | 1.000.000 |
| Chi phí chung | Theo xác nhận ngày 14/06 | 500.000 |
| Nhân công làm lại | 6 bộ làm lại, ghi một lần | 120.000 |
| **Tổng chi phí lệnh** | | **7.650.000** |

Kiểm tra phép cộng:

~~~text
5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000
= 7.650.000 đồng
~~~

Chi phí làm lại chỉ được ghi một lần dù CF-16 được gửi tới ERP hai lần. Sáu vòng thay thế đã được cấp bằng phiếu vật tư riêng; không phát sinh thêm lần xuất khi ERP nhận event CF-16.

### 9.2. So sánh với giá nhập chuẩn

Giá nhập tiêu chuẩn là 75.000 đồng/bộ. Với 95 bộ tốt:

~~~text
Standard receipt value = 95 × 75.000
                       = 7.125.000 đồng

Actual order cost      = 7.650.000 đồng
Adverse variance       = 7.650.000 - 7.125.000
                       = 525.000 đồng
~~~

Chênh lệch 525.000 đồng là bất lợi trước quyết toán. Không phân bổ chênh lệch này vào giá vốn trong bài thử. Theo tình huống, khi quyết toán phải chuyển đủ 525.000 đồng sang đối tượng nhận chênh lệch đã được phê duyệt, sau đó số dư lệnh MO-06 về 0.

### 9.3. Đối chiếu tồn kho và giá vốn sau xuất

Sau khi nhập 95 bộ và xuất 30 bộ:

- Tồn thành phẩm: 65 bộ.
- Giá trị tồn theo giá chuẩn: 65 × 75.000 = 4.875.000 đồng.
- Giá vốn xuất 30 bộ: 30 × 75.000 = 2.250.000 đồng.
- Tổng giá trị tồn và giá vốn theo giá chuẩn: 7.125.000 đồng.

Không cộng lại chi phí lệnh vào giá vốn sau khi đã chuyển chi phí theo cơ chế giá chuẩn và quyết toán. Không đưa chênh lệch 525.000 đồng vào giá vốn vì dữ kiện bài yêu cầu chuyển sang đối tượng nhận chênh lệch được duyệt.

### 9.4. Kiểm soát WIP

Tại 15/06, 6 bộ chờ làm lại được theo dõi riêng. Theo giả định giản lược, giá trị vật tư đã cấp cho phần dở dang là 6 × 60.000 = 360.000 đồng. Đây là thông tin phục vụ kiểm thử trạng thái WIP tại mốc đó.

Không cộng thêm 360.000 đồng vào tổng chi phí 7.650.000 đồng. Khi 6 bộ hoàn tất làm lại và được QM quyết định, WIP cuối của MO-06 bằng 0. Nếu hệ thống có phương pháp WIP/variance khác, phải kiểm thử theo cấu hình đã phê duyệt; không coi giả định 360.000 là công thức mặc định của ERP.

### 9.5. Test case CO/FI

| Test | Thao tác | Kết quả mong đợi |
|---|---|---|
| COST-01 | Tập hợp vật tư 100 thân và 206 vòng. | 6.030.000 đồng vật tư. |
| COST-02 | Ghi nhận 1.000.000 nhân công và 500.000 chi phí chung. | Chi phí cơ sở 7.530.000 đồng trước làm lại. |
| COST-03 | Nhận CF-16 hai lần. | Chỉ cộng 120.000 đồng một lần; tổng lệnh 7.650.000. |
| COST-04 | So GR 95 bộ theo giá chuẩn. | Giá trị nhập 7.125.000 đồng. |
| COST-05 | Tính variance trước settlement. | Bất lợi 525.000 đồng. |
| COST-06 | Quyết toán sang receiver đã duyệt. | Số dư lệnh về 0; không tự phân bổ vào COGS. |
| COST-07 | Đối chiếu tồn và giá vốn sau PX-06. | Tồn 4.875.000 và giá vốn 2.250.000 theo giá chuẩn. |
| COST-08 | Kiểm tra WIP ngày 15/06 và cuối lệnh. | 360.000 theo giả định tại mốc 15/06; WIP cuối bằng 0; không cộng trùng. |

## 10. Đối chiếu chứng từ xuyên phân hệ

### 10.1. Chuỗi chứng từ cần truy vết

| Bước | Chứng từ/dữ liệu | Hệ thống hoặc owner | Quan hệ cần kiểm tra |
|---|---|---|---|
| Nhu cầu | Production plan/requirement | PP | Vật tư và số lượng cần sản xuất. |
| Phát hành | MO-06, BOM B1, EC-06 | PP | Ngày hiệu lực và phê duyệt. |
| Cấp vật tư | Material documents G-14, G-16 | MM/Warehouse | Lệnh, vật tư, lô, số lượng. |
| Xác nhận | MES operation confirmation, CF-16 | MES/Integration | Event ID, operation, good/rework/scrap. |
| Chất lượng | Inspection/usage decision | QM | Lô TP-14/TP-16 và số lượng được giải phóng. |
| Nhập thành phẩm | Goods receipt | Warehouse/MM | 95 bộ, lô và tham chiếu MO-06. |
| Xuất giao | PX-06 | SD/Warehouse | 30 bộ TP-14 cho KH-06. |
| Giá thành | Actual cost/variance/settlement | CO/FI | 7.650.000, GR 7.125.000, variance 525.000, order balance 0. |

### 10.2. Quy tắc đối chiếu xuyên hệ thống

- Mỗi sự kiện MES phải có event ID và tham chiếu lệnh ổn định.
- Mỗi phiếu kho phải có material document ID, batch, quantity và movement type.
- Mỗi quyết định QM phải tham chiếu inspection lot/batch.
- Mỗi goods receipt phải tham chiếu lệnh và trạng thái chất lượng.
- Mỗi goods issue phải tham chiếu delivery/customer và batch đã được phép xuất.
- Mỗi chi phí phải có cost element, nguồn phát sinh và đối tượng nhận.
- Không dùng mô tả tự do làm khóa liên kết chính nếu có ID chứng từ ổn định.

### 10.3. Sơ đồ phụ thuộc và điểm kiểm soát

~~~mermaid
flowchart TD
    A["PP: MO-06 / BOM B1 / EC-06"] --> B["MM: nhu cầu và cấp phát G-14, G-16"]
    B --> C["MES: xác nhận sản xuất và CF-16"]
    C --> D["QM: đạt / làm lại / loại"]
    D --> E["Kho: GR 95 bộ tốt"]
    E --> F["SD/Warehouse: PX-06 xuất 30"]
    B --> G["CO: vật tư và hoạt động"]
    C --> G
    D --> G
    E --> G
    F --> H["FI/CO: giá vốn, variance và settlement"]
    G --> H
~~~

## 11. Kế hoạch kiểm thử SIT và UAT

### 11.1. Phân biệt SIT và UAT

- **SIT** xác minh dữ liệu và trạng thái truyền đúng giữa PP, MM, MES, QM, kho, SD, CO và FI; bao gồm lỗi, retry, mapping và chứng từ phát sinh.
- **UAT** xác minh người dùng thực hiện được quy trình đúng chính sách nhà máy, kiểm soát chất lượng, cấp phát và phê duyệt giá thành.

SIT có thể chứng minh message được xử lý đúng kỹ thuật nhưng không thay thế xác nhận của quản đốc, thủ kho, QM hoặc kế toán giá thành. UAT phải dùng dữ liệu đủ đại diện và có người dùng đúng vai trò.

### 11.2. Ma trận test liên phòng ban

| ID | Phân hệ đầu | Phân hệ nhận | Kịch bản | Bằng chứng chính |
|---|---|---|---|---|
| XFT-01 | PP | MM | Phát hành MO-06 với B1 và nhu cầu 100 thân/200 G1. | MO-06, BOM version, reservation/requirement. |
| XFT-02 | MM | Warehouse | Cấp G-14 và G-16 theo đúng lệnh/lô. | Material documents, batch ledger. |
| XFT-03 | MES | ERP/PP | Nhận CF-16 và message replay. | Event ID, confirmation log, actual cost. |
| XFT-04 | MES | QM | 90 đạt, 6 làm lại, 4 loại; sau tái kiểm 5 đạt, 1 loại. | Production confirmation, inspection/usage decision. |
| XFT-05 | QM | Warehouse | Chỉ nhập 95 bộ tốt. | QM release và goods receipt. |
| XFT-06 | Warehouse | SD/Inventory | Xuất 30 bộ TP-14 cho KH-06. | PX-06, goods issue, stock by batch. |
| XFT-07 | PP/MM/MES | CO | Tập hợp chi phí vật tư, nhân công, overhead và rework. | Cost line items, source reference. |
| XFT-08 | CO | FI/Inventory | So giá chuẩn, variance và quyết toán. | GR value, variance report, settlement document. |
| XFT-09 | PP | PP | MO-07 chọn B2 trên bản sao. | BOM selection log; không có issue từ MO-06. |
| XFT-10 | MM | PP | Shortage 10 G1 trên bản sao, bổ sung 16. | Availability report và material receipt/issue. |

### 11.3. Điều kiện tiền đề

Trước mỗi lượt test:

- Khôi phục trạng thái ban đầu của môi trường và dữ liệu liên quan.
- Xác nhận không có chứng từ của lần chạy trước còn hiệu lực.
- Xác định rõ ca chính hay bản sao của MO-07/shortage.
- Chốt ngày, giờ, timezone và phiên bản dữ liệu.
- Xác nhận user role và quyền thực hiện từng bước.
- Lưu run ID, test data version và bằng chứng trước khi chạy.

Không tái sử dụng dữ liệu của nhánh đã kết thúc nếu việc đó làm thay đổi số dư kho hoặc trạng thái lệnh của ca chính.

## 12. Quản lý lỗi và chạy lại kiểm thử

### 12.1. Phân loại lỗi theo điểm phát sinh

| Nhóm lỗi | Ví dụ | Tác động liên phòng ban | Hướng xử lý |
|---|---|---|---|
| Master/BOM | Chọn sai B1/B2 hoặc vật tư chưa được mở rộng cho nhà máy. | PP tính sai nhu cầu; MM cấp sai vật tư; CO tính sai chi phí. | Dừng lệnh, xác minh hiệu lực và master data, chạy lại từ bước bị ảnh hưởng. |
| Availability | Không phát hiện thiếu 10 vòng trên bản sao. | Kế hoạch phát hành lệnh không khả thi; kho thiếu vật tư. | Sửa dữ liệu tồn/requirement, chạy lại availability và lưu kết quả. |
| Goods issue | Cấp sai batch hoặc xuất 6 vòng hai lần. | Tồn kho sai, traceability đứt, actual cost tăng. | Chặn bước tiếp theo, đảo chứng từ hợp lệ và đối chiếu lại batch. |
| MES integration | CF-16 bị xử lý hai lần. | Sản lượng, tiêu hao và chi phí làm lại bị nhân đôi. | Kiểm tra event ID/idempotency, sửa consumer và replay có kiểm soát. |
| QM | 6 bộ chờ tái kiểm bị giải phóng sớm. | Hàng chưa đạt vào kho khả dụng. | Giữ/cách ly lô, sửa trạng thái và xác minh quyết định chất lượng. |
| Goods receipt | Nhập 100 thay vì 95 bộ tốt. | Tồn thành phẩm và giá trị tồn sai. | Đối chiếu QM, đảo phần nhập sai theo quy trình và nhập đúng lượng. |
| Costing | Chi phí làm lại ghi hai lần hoặc WIP cộng trùng. | Actual cost và variance sai. | Truy source document, đảo dòng trùng và chạy lại tính giá thành. |
| Settlement | Chênh lệch 525.000 chưa về đúng receiver hoặc lệnh còn số dư. | Lệnh không đóng, báo cáo chi phí sai. | Kiểm tra settlement rule, receiver và chứng từ quyết toán. |

### 12.2. Quy tắc ghi nhận defect

Mỗi defect cần có:

- Test ID, run ID và môi trường.
- Bước xảy ra lỗi, thời điểm và người thực hiện.
- Dữ liệu đầu vào, chứng từ nguồn và correlation/event ID.
- Kết quả mong đợi và kết quả thực tế.
- Phân hệ gửi, phân hệ nhận và owner hai phía.
- Tác động tới tồn kho, sản lượng, chất lượng, WIP, chi phí hoặc khách hàng.
- Mức độ nghiêm trọng, người xử lý và hạn xử lý.
- Bằng chứng trước/sau sửa và kết quả retest.

Không đóng defect chỉ vì giao diện không còn báo lỗi. Phải xác minh lại số dư, chứng từ và tác động ở các phân hệ phụ thuộc.

### 12.3. Quy tắc reset và retest

1. Xác định những chứng từ đã tạo trong lượt lỗi.
2. Đánh giá có thể đảo, hủy hoặc reset theo thủ tục môi trường thử hay không.
3. Giữ nguyên log và bằng chứng của lượt lỗi.
4. Không xóa lịch sử để làm sạch báo cáo test.
5. Reset/đảo đúng thứ tự phụ thuộc, sau đó xác minh số dư nền.
6. Chạy lại từ điểm kiểm soát bị ảnh hưởng và các bước downstream cần thiết.
7. So sánh kết quả retest với baseline và lưu run ID mới.

Không chạy lại toàn bộ lệnh khi một event bị gửi lặp nếu thao tác không idempotent. Không tạo phiếu cấp phát mới chỉ để làm cho xác nhận MES được xử lý.

## 13. Đối soát tổng hợp ca chính MO-06

### 13.1. Đối soát sản lượng

| Chỉ tiêu | Số lượng |
|---|---:|
| Sản lượng đã qua công đoạn lắp ráp | 100 |
| Đạt lần đầu | 90 |
| Chờ làm lại tại 15/06 | 6 |
| Loại ban đầu | 4 |
| Làm lại đạt | 5 |
| Làm lại bị loại | 1 |
| **Tổng đạt cuối cùng** | **95** |
| **Tổng phế cuối cùng** | **5** |
| WIP cuối | 0 |

Kiểm tra:

~~~text
100 bộ ban đầu = 90 đạt lần đầu + 6 chờ làm lại + 4 loại
6 bộ làm lại = 5 đạt + 1 loại
95 bộ tốt = 90 + 5
5 bộ phế = 4 + 1
95 tốt + 5 phế = 100 bộ ban đầu
~~~

### 13.2. Đối soát vật tư

| Vật tư | Tồn đầu | Xuất | Tồn cuối | Kiểm tra |
|---|---:|---:|---:|---|
| Thân | 105 | 100 | 5 | 100 thân tương ứng 100 bộ đã qua lắp ráp. |
| Vòng G1 | 220 | 206 | 14 | 190 trên sản phẩm tốt + 10 trên hàng phế + 6 vòng tháo bỏ. |

Không đưa 6 vòng tháo bỏ trở lại tồn. Không xuất thêm 6 vòng khi nhận CF-16 vì phiếu G-16 đã ghi nhận riêng.

### 13.3. Đối soát nhập/xuất thành phẩm

| Chỉ tiêu | Số lượng |
|---|---:|
| TP-14 nhập | 90 |
| TP-16 nhập | 5 |
| Tổng nhập thành phẩm | 95 |
| PX-06 xuất từ TP-14 | 30 |
| Tồn TP-14 | 60 |
| Tồn TP-16 | 5 |
| **Tồn thành phẩm cuối** | **65** |

Phải đối chiếu batch và chứng từ xuất. Không được ghi nhận PX-06 xuất từ TP-16.

### 13.4. Đối soát chi phí và giá trị

| Chỉ tiêu | Giá trị |
|---|---:|
| Chi phí thực tế MO-06 | 7.650.000 |
| Giá trị nhập 95 bộ theo chuẩn | 7.125.000 |
| Chênh lệch bất lợi trước quyết toán | 525.000 |
| Giá trị tồn 65 bộ theo chuẩn | 4.875.000 |
| Giá vốn 30 bộ xuất theo chuẩn | 2.250.000 |
| Chênh lệch chuyển sang receiver được duyệt | 525.000 |
| Số dư lệnh sau quyết toán | 0 |

Giá trị tồn và giá vốn theo chuẩn cộng lại bằng giá trị nhập theo chuẩn: 4.875.000 + 2.250.000 = 7.125.000 đồng. Chênh lệch 525.000 được xử lý riêng theo settlement rule đã duyệt, không cộng lần nữa vào giá vốn.

## 14. Vai trò, trách nhiệm và sign-off

| Vai trò | Xác nhận | Bằng chứng |
|---|---|---|
| Production planner | Ngày phát hành, sản lượng, BOM version và nhu cầu. | MO-06, B1, EC-06, requirement list. |
| Material planner/storeroom | Availability, shortage, batch và số lượng cấp phát. | Availability report, G-14, G-16, stock balance. |
| MES owner | Operation confirmation, good/scrap/rework và event deduplication. | MES log, CF-16, event ID, confirmation. |
| QM owner | Inspection, usage decision và số lượng được giải phóng. | Inspection record, TP-14/TP-16 status, scrap disposition. |
| Finished-goods warehouse | GR 95, xuất PX-06 30 và tồn 65. | Goods receipt, goods issue, batch stock. |
| Cost accountant/CO | Actual cost, standard receipt, variance và settlement. | Cost line items, variance report, settlement document. |
| Finance/FI | Đối chiếu tài khoản và kỳ ghi nhận theo cấu hình. | Journal, inventory/CO reconciliation. |
| Test lead | Phạm vi, run ID, defect, retest và kết luận. | Test log, evidence index, sign-off matrix. |

### 14.1. Nguyên tắc ký xác nhận

- PP xác nhận lệnh và BOM, không ký thay kho về số lượng thực cấp.
- Kho xác nhận chứng từ và tồn, không ký thay QM về chất lượng.
- QM xác nhận trạng thái đạt/loại, không ký thay CO về giá thành.
- CO xác nhận tập hợp và quyết toán, không tự xác nhận chất lượng hoặc giao hàng.
- Test lead tổng hợp bằng chứng nhưng không thay thế phê duyệt nghiệp vụ của owner.

### 14.2. Điều kiện vào và ra kiểm thử

**Điều kiện bắt đầu (Entry criteria):**

- Dữ liệu master, BOM, routing và phiên bản hiệu lực được phê duyệt.
- Môi trường và tích hợp PP/MM/MES/QM/warehouse/CO/FI sẵn sàng.
- Tồn đầu và test data được chốt.
- User role và quyền kiểm thử đã được cấp.
- Có test case, expected result và người thực hiện/kiểm tra.

**Điều kiện hoàn tất (Exit criteria):**

- Tất cả test trọng yếu có kết quả và bằng chứng.
- Sản lượng, vật tư, WIP, GR, GI và chi phí khớp dữ liệu tình huống.
- Không còn defect nghiêm trọng ảnh hưởng tồn, chất lượng, giao hàng hoặc tài chính.
- Event replay không tạo sản lượng, vật tư hoặc chi phí trùng.
- Lệnh được quyết toán về số dư 0 theo tình huống.
- Các owner ký xác nhận đúng phạm vi.

## 15. Bài tập thực hành NM-06

Sử dụng đúng dữ liệu ca chính MO-06:

- NM01, tháng 06/2026, giờ Việt Nam; MO-06 phát hành 14/06 cho 100 bộ V6.
- MO-06 giữ BOM B1 theo EC-06 ký ngày 13/06; B1 dùng một thân và hai vòng G1 mỗi bộ.
- Tồn đầu: 105 thân giá 50.000 đồng và 220 vòng G1 giá 5.000 đồng.
- Ngày 14/06 cấp 100 thân và 200 vòng G-14; nhân công 1.000.000 đồng, chi phí chung 500.000 đồng.
- Ngày 15/06: 90 đạt, 6 chờ làm lại, 4 loại.
- Ngày 16/06: cấp 6 vòng G-16 để thay vòng cũ; công làm lại 120.000 đồng.
- CF-16 do MES ghi 14:00, tới ERP 14:20 và lặp 14:25.
- Ngày 17/06: tái kiểm 5 đạt, 1 loại; nhập kho 95 bộ tốt; xuất 30 TP-14 theo PX-06 cho KH-06.
- Giá nhập chuẩn 75.000 đồng/bộ; không có giao dịch khác; bỏ qua thuế.

**Yêu cầu:**

1. Xác định vì sao MO-06 phải dùng B1 và MO-07 trên bản sao phải dùng B2.
2. Tính nhu cầu ban đầu, tổng vòng đã xuất và tồn cuối từng vật tư.
3. Lập trạng thái sản lượng tại 15/06 và kết quả cuối sau làm lại.
4. Nêu cách chống xử lý lặp CF-16 và vì sao không xuất thêm 6 vòng khi nhận event.
5. Tính số lượng nhập kho, xuất giao và tồn thành phẩm theo TP-14/TP-16.
6. Tính tổng chi phí thực tế, giá trị nhập theo chuẩn và variance.
7. Giải thích cách xử lý WIP 360.000 đồng tại 15/06 mà không cộng trùng.
8. Nêu các bằng chứng và vai trò cần ký trước khi đóng kiểm thử.

### 15.1. Hướng tự đối chiếu

| Nội dung | Kết quả |
|---|---|
| BOM MO-06 | B1 theo EC-06; 100 thân, 200 vòng G1 ban đầu. |
| BOM MO-07 trên bản sao | B2; 10 thân và 20 vòng G2; không lấy từ kho MO-06. |
| Vật tư cuối | 5 thân, 14 vòng G1; tổng 206 vòng đã xuất. |
| Sản lượng ngày 15/06 | 90 đạt, 6 WIP chờ làm lại, 4 loại. |
| Sản lượng cuối | 95 tốt, 5 phế, WIP 0. |
| CF-16 | 6 bộ làm lại, 6 vòng thay, 120.000 đồng công chỉ ghi một lần. |
| Thành phẩm | 95 nhập; 30 xuất từ TP-14; tồn 60 TP-14 + 5 TP-16 = 65. |
| Chi phí | 5.000.000 + 1.030.000 + 1.000.000 + 500.000 + 120.000 = 7.650.000 đồng. |
| Giá trị nhập chuẩn | 95 × 75.000 = 7.125.000 đồng. |
| Variance | 7.650.000 - 7.125.000 = 525.000 đồng bất lợi. |
| Sau settlement | 525.000 chuyển sang receiver được duyệt; số dư lệnh bằng 0. |
| WIP | 6 × 60.000 = 360.000 đồng tại mốc 15/06 theo giả định giản lược; không cộng thêm vào tổng chi phí. |

Phép thử shortage riêng: trên bản sao chỉ có 190 vòng khi phát hành, thiếu 10; bổ sung 16 trước cấp phát để đáp ứng 10 vòng thiếu ban đầu và 6 vòng làm lại; tồn G1 cuối bằng 0. Không cộng số liệu của bản sao vào ca chính.

## 16. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chọn BOM theo ngày hiện tại thay vì ngày phát hành/phê duyệt | Nhu cầu vật tư và giá thành sai. | Kiểm tra version, validity date và EC-06. |
| Coi dự trữ là đã cấp phát | Số tồn và actual consumption không khớp. | Đối chiếu reservation với material document. |
| Bỏ qua shortage trước phát hành | Lệnh không khả thi, phát sinh cấp thiếu hoặc dừng chuyền. | Chạy availability và kiểm tra shortage trên bản sao. |
| Nhận CF-16 hai lần | Sản lượng, vật tư và công làm lại tăng gấp đôi. | Event ID ổn định và xử lý idempotent. |
| Xuất thêm vật tư khi nhận confirmation | Tiêu hao vật tư trùng. | Liên kết event với phiếu G-16 đã ghi. |
| Nhập 6 bộ chờ tái kiểm | Thành phẩm chưa đạt vào kho khả dụng. | Chờ usage decision của QM. |
| Nhập 100 bộ thay vì 95 | Tồn thành phẩm cao hơn sản lượng đạt. | Đối chiếu 5 bộ phế và 95 bộ tốt. |
| Cộng WIP 360.000 vào tổng chi phí lần nữa | Actual cost bị nhân đôi. | WIP là trạng thái/định giá tại mốc, không phải chi phí bổ sung. |
| Ghi chi phí làm lại hai lần | Variance tăng sai. | Kiểm tra CF-16 và source reference. |
| Phân bổ variance vào COGS trái giả định | Giá vốn và tồn kho sai. | Settlement theo receiver được duyệt; không tự phân bổ. |
| Ký đóng lệnh khi còn số dư | Cost object chưa hoàn tất. | Kiểm tra settlement document và order balance bằng 0. |

## 17. Checklist nghiệm thu kiểm thử liên phòng ban

### Kế hoạch và vật tư

- [ ] MO-06 dùng B1 đúng hiệu lực và phê duyệt EC-06.
- [ ] MO-07 dùng B2 trên bản sao độc lập.
- [ ] Availability và shortage được kiểm tra trước cấp phát.
- [ ] G-14/G-16, vật tư, lô và số lượng được truy vết.
- [ ] Tồn cuối 5 thân và 14 vòng G1 được đối chiếu.

### MES và chất lượng

- [ ] Xác nhận 90 đạt, 6 chờ làm lại, 4 loại tại 15/06.
- [ ] CF-16 được xử lý một lần dù nhận hai lần.
- [ ] 6 vòng thay được đối chiếu với phiếu G-16, không xuất thêm.
- [ ] Tái kiểm 5 đạt và 1 loại.
- [ ] TP-14 và TP-16 có trạng thái/lô riêng.

### Kho và giao hàng

- [ ] Chỉ 95 bộ tốt được nhập kho.
- [ ] Không nhập 5 bộ phế hoặc 6 bộ chưa tái kiểm.
- [ ] PX-06 xuất 30 bộ từ TP-14.
- [ ] Tồn cuối 60 TP-14 + 5 TP-16 = 65.
- [ ] Không xuất từ lô bị giữ hoặc vượt tồn.

### Chi phí và quyết toán

- [ ] Chi phí vật tư 6.030.000 đồng.
- [ ] Nhân công ban đầu 1.000.000 và công làm lại 120.000.
- [ ] Chi phí chung 500.000 đồng.
- [ ] Tổng actual cost 7.650.000 đồng.
- [ ] Giá trị nhập chuẩn 7.125.000 đồng.
- [ ] Variance bất lợi 525.000 đồng được chuyển sang receiver được duyệt.
- [ ] WIP 360.000 tại 15/06 không bị cộng trùng; WIP cuối bằng 0.
- [ ] Tồn chuẩn 4.875.000 và giá vốn chuẩn 2.250.000 được đối chiếu.
- [ ] Số dư lệnh sau quyết toán bằng 0.

### Bằng chứng và sign-off

- [ ] Run ID, test data, thời điểm và môi trường được ghi.
- [ ] Log PP/MM/MES/QM/warehouse/CO/FI được liên kết theo chứng từ.
- [ ] Defect, retest và ngoại lệ có owner và kết quả.
- [ ] PP, kho, MES, QM, CO/FI và test lead ký đúng phạm vi.
- [ ] Điều kiện exit criteria đạt trước khi đóng kiểm thử.

**Đầu ra cần đạt:** bộ test liên phòng ban có thể tái lập từ MO-06, bằng chứng phiên bản BOM và availability, chứng từ cấp phát và xác nhận MES, quyết định QM, goods receipt/goods issue, đối soát tồn kho và báo cáo giá thành. Khi số lượng, trạng thái và chi phí khớp xuyên suốt các phân hệ, dự án mới có cơ sở nghiệm thu quy trình sản xuất.
