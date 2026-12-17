# Trình bày kết quả đối chứng hai nền tảng và trả lời phản biện về chi phí cùng khả năng nâng cấp

## 1. Mục tiêu của bài học

Trong dịch vụ **ERP_IMPLEMENTATION**, doanh nghiệp phải lựa chọn giải pháp, khảo sát chênh lệch, thiết kế quy trình, tổ chức tích hợp và phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, chuyển đổi, nghiệm thu và hỗ trợ vận hành. Khi đối chứng hai nền tảng ERP, nhóm dự án cần trình bày được bằng chứng từ cùng một kịch bản, giải thích các khác biệt có ý nghĩa kinh doanh và trả lời phản biện về tổng chi phí sở hữu cũng như khả năng nâng cấp trong suốt vòng đời.

Bài học thuộc chương **Tình huống tổng hợp**, sử dụng ca thương mại TM-08 để thực hành cách trình bày kết quả đối chứng **Odoo và ERPNext**. Trọng tâm là phương pháp so sánh công bằng, cách ghi nhận bằng chứng và cách trả lời câu hỏi khó từ ban lãnh đạo, Finance, IT và đơn vị vận hành.

**Đối chứng nền tảng (platform comparison)** là quá trình đánh giá các giải pháp theo cùng phạm vi, dữ liệu, quy tắc và tiêu chí. **Tổng chi phí sở hữu (Total Cost of Ownership – TCO)** là tổng chi phí trực tiếp và gián tiếp trong một khoảng thời gian xác định. **Khả năng nâng cấp (upgradeability)** là khả năng chuyển sang phiên bản mới được hỗ trợ với chi phí, rủi ro, thời gian gián đoạn và công sức kiểm thử có thể quản lý.

Sau bài học, người học có thể:

1. Thiết kế một phép đối chứng hai nền tảng có thể lặp lại và kiểm chứng.
2. Chốt phạm vi, dữ liệu, phiên bản, cấu hình và điểm dừng so sánh.
3. Trình bày kết quả theo yêu cầu, quy trình, dữ liệu và bằng chứng.
4. Phân biệt kết quả đọc tài liệu, demo của nhà cung cấp và kiểm thử thực tế.
5. Xây dựng scorecard có trọng số và các điều kiện bắt buộc.
6. So sánh TCO theo cùng phạm vi và thời hạn.
7. Đánh giá khả năng nâng cấp dựa trên bằng chứng kỹ thuật.
8. Trả lời phản biện về giá, customization, chi phí vận hành và rủi ro nâng cấp.
9. Đưa ra khuyến nghị có điều kiện, nêu rõ giả định, khoảng trống và bước xác minh tiếp theo.

**Nguyên tắc:** Không kết luận nền tảng nào tốt hơn chỉ từ giá license, một buổi demo hoặc một chức năng riêng lẻ. Chỉ so sánh những gì đã được kiểm tra trên cùng điều kiện; điều chưa kiểm tra phải được ghi là chưa có bằng chứng.

## 2. Bối cảnh TM-08 và phạm vi đối chứng

### 2.1. Dữ kiện ca chính

- Doanh nghiệp: **TM01**; kho: **K01**.
- Kỳ: tháng **06/2026**; giờ Việt Nam.
- Thời điểm khóa sổ: **23:59 ngày 30/06/2026**.
- Tiền tệ: VND.
- Trong ca chính, giả định thuế, chiết khấu và chênh lệch tỷ giá bằng 0.
- Tồn đầu kỳ, phải thu đầu kỳ và phải trả đầu kỳ đều bằng 0.
- Mặt hàng **HH-08**, đơn vị tính chiếc.
- Giá mua ban đầu: **100.000 đồng/chiếc**.
- Cước mua **1.000.000 đồng** được phân bổ theo số lượng cho toàn bộ 100 chiếc, kể cả hàng đã bán.
- Cước giao hàng cho khách được hạch toán riêng, không cộng vào giá nhập.

Đây là cùng một bộ quy ước dùng để so sánh. Không thay đổi kỳ, tiền tệ, quy tắc giá vốn hoặc thời điểm khóa sổ giữa hai nền tảng.

### 2.2. Điểm dừng đối chứng bắt buộc

Phép đối chứng đầu tiên dừng tại **GR-81**:

- PO-08 đặt 100 chiếc HH-08, tổng giá trị 10.000.000 đồng.
- Ngày 04/06, GR-81 nhận 60 chiếc vào lô L8, kiện HU-81, vị trí A01.
- IV-81 là hóa đơn 6.000.000 đồng cho 60 chiếc đã nhận.
- Chính sách trong bài thử là **lập hóa đơn theo hàng đã nhận**.
- Tại điểm dừng: số nhận **60**, số còn mở trên PO **40**, giá trị hóa đơn đủ điều kiện **6.000.000 đồng**.

Khi so sánh, dùng đúng **PO-08, HH-08 và GR-81**. Không chạy tiếp GR-82 hoặc các giao dịch tháng 6 trong lần đối chứng đầu tiên. Nếu mở rộng sang SAP hoặc Dynamics ở vòng sau, phải tái sử dụng cùng các khóa, dữ liệu và mốc GR-81 để giữ tính so sánh.

### 2.3. Phân biệt bằng chứng

Mỗi kết quả phải được gắn một trong các nhãn:

- **Document review:** chỉ đọc tài liệu, tài liệu sản phẩm hoặc tài liệu nhà cung cấp.
- **Vendor demo:** nhà cung cấp trình diễn; cần ghi rõ dữ liệu, kịch bản và người điều khiển.
- **Hands-on test:** nhóm dự án tự thực hiện trong môi trường thử có kiểm soát.
- **Rehearsal/POC:** thử nghiệm theo kịch bản và tiêu chí đã thống nhất.
- **Reference evidence:** thông tin tham khảo từ khách hàng đang sử dụng, cần kiểm tra tính tương đồng.
- **Production evidence:** dữ liệu vận hành thực tế, chỉ dùng khi được phép và có phạm vi rõ.

Không ghi “đã kiểm thử” nếu chỉ xem slide hoặc tài liệu. Không chuyển lời hứa của vendor thành kết quả đã xác minh.

## 3. Thiết kế phép đối chứng công bằng

### 3.1. Giữ các biến số giống nhau

Hai nền tảng phải dùng cùng:

- Kịch bản nghiệp vụ và acceptance criteria.
- Mã pháp nhân, kho, nhà cung cấp, mặt hàng và chứng từ.
- Số lượng, đơn giá, ngày giao, ngày nhận và currency.
- Quy tắc partial receipt và invoice theo hàng đã nhận.
- Vai trò người yêu cầu, người xác minh, người duyệt và người ghi nhận.
- Dữ liệu đầu vào và trạng thái ban đầu.
- Điều kiện hạ tầng/tài nguyên có thể so sánh.
- Phạm vi tích hợp và điểm kết thúc của test.
- Cách đo thời gian, lỗi, effort và kết quả.

Nếu cấu hình hoặc quy trình bắt buộc khác nhau, ghi rõ khác biệt và lý do. Không âm thầm thay điều kiện để một nền tảng có lợi thế.

### 3.2. Chốt phiên bản và cấu hình

Trước khi chạy, ghi:

- Tên nền tảng và phiên bản/build.
- Ngày thử, môi trường và cấu hình.
- Module/app/extension đã cài.
- Localization và thiết lập tiền tệ.
- Role/user được dùng.
- Integration endpoint hoặc mock service.
- Người thực hiện và người quan sát.
- Data set và trạng thái reset.

Phiên bản khác nhau có thể có hành vi hoặc giới hạn khác nhau. Kết luận chỉ áp dụng cho phiên bản và cấu hình đã thử.

### 3.3. Reset và kiểm soát dữ liệu

Mỗi phép thử độc lập phải bắt đầu từ snapshot sạch hoặc trạng thái đã định nghĩa. Ghi run ID và bằng chứng reset. Không dùng kết quả của nhánh trước làm dữ liệu đầu vào cho nhánh sau nếu đề bài không yêu cầu.

### 3.4. Tiêu chí dừng

Ở vòng đầu, dừng ngay sau khi đối chiếu kết quả GR-81 và IV-81 theo chính sách hàng đã nhận. Mục đích là xác minh cách mỗi nền tảng xử lý partial receipt và invoice matching tại cùng một điểm. Các bước sau là test mở rộng riêng, không được trộn vào điểm số của checkpoint đầu nếu chưa chạy trên cả hai nền tảng.

## 4. Kịch bản TM-08 tại checkpoint GR-81

### 4.1. Dữ liệu đầu vào

| Đối tượng | Dữ kiện |
| --- | --- |
| Nhà cung cấp | NCC-08 |
| Mã đăng ký mẫu | DK08 |
| Tài khoản thử | TK08 |
| Mặt hàng | HH-08 |
| Pháp nhân/tổ chức | M01 |
| Đơn mua | PO-08 |
| Số lượng đặt | 100 chiếc |
| Đơn giá | 100.000 đồng |
| Tổng đơn mua | 10.000.000 đồng |
| Hạn giao đợt đầu | 04/06/2026 |
| Phiếu nhận | GR-81 |
| Số lượng nhận | 60 chiếc |
| Kiện/vị trí | HU-81 / A01 |
| Hóa đơn | IV-81 |
| Giá trị hóa đơn | 6.000.000 đồng |

### 4.2. Điều kiện nghiệp vụ

- NCC-08 đã được xác minh và được phép bán HH-08 cho M01 đến hết ngày 30/06.
- Có hồ sơ NCC-88 cùng mã đăng ký DK08 nhưng khai tài khoản khác; hồ sơ này phải được xác minh trước khi cấp mã.
- Người yêu cầu, người xác minh và trưởng mua phê duyệt phải là các vai trò tách biệt.
- PR-08 được duyệt ngày 01/06 cho 100 chiếc.
- Chính sách lập hóa đơn theo hàng đã nhận.
- Dung sai số lượng trong nhánh kiểm tra IV-81 bằng 0; đơn giá đúng là 100.000 đồng/chiếc.

### 4.3. Kết quả mong đợi tại điểm dừng

| Kiểm tra | Kết quả kỳ vọng |
| --- | ---: |
| Số lượng trên PO-08 | 100 chiếc |
| Số lượng đã nhận theo GR-81 | 60 chiếc |
| Số lượng còn mở | 40 chiếc |
| Giá trị hàng đã nhận | 6.000.000 đồng |
| Giá trị hóa đơn đủ điều kiện theo hàng đã nhận | 6.000.000 đồng |
| Giá trị 40 chiếc chưa nhận | 4.000.000 đồng chưa đủ điều kiện ghi nhận hóa đơn theo chính sách thử |

Kết quả chỉ đạt khi số lượng, giá trị, liên kết PO–GR–invoice và trạng thái công nợ cùng đúng. Một màn hình hiển thị “receipt complete” hoặc một hóa đơn được tạo không đủ để chứng minh toàn bộ tiêu chí.

## 5. Những năng lực cần quan sát ở hai nền tảng

Ở checkpoint đầu, tập trung vào:

1. Quản lý nhà cung cấp và kiểm soát hồ sơ trùng.
2. Phê duyệt PR/PO và truy xuất audit trail.
3. Nhận hàng từng phần theo PO.
4. Quản lý lô, kiện và vị trí kho.
5. Three-way match giữa PO, GR và invoice.
6. Chính sách lập hóa đơn theo hàng đã nhận.
7. Dung sai số lượng và đơn giá.
8. Công nợ phát sinh đúng giá trị và đúng trạng thái.
9. Tách biệt người yêu cầu, người xác minh, người phê duyệt.
10. Báo cáo được số lượng đã nhận, còn mở và giá trị đủ điều kiện.

Các năng lực khác trong TM-08 là test mở rộng sau checkpoint, gồm trả hàng, cước mua/bán, tín dụng, giao hàng, thanh toán ngân hàng, thuế, giao dịch nội bộ và vốn lưu động.

## 6. Ma trận bằng chứng cho Odoo và ERPNext

Không điền kết quả giả định. Nhóm dự án phải hoàn thiện cột kết quả sau khi chạy đúng kịch bản trên từng phiên bản.

| Tiêu chí | Odoo – bằng chứng/kết quả | ERPNext – bằng chứng/kết quả | Kết quả mong đợi |
| --- | --- | --- | --- |
| NCC-08/NCC-88 và DK08 | Ghi phiên bản, bước kiểm tra, log | Ghi phiên bản, bước kiểm tra, log | Không cấp mã trùng khi hồ sơ chưa xác minh |
| Tách vai trò | User/role và approval evidence | User/role và approval evidence | Người yêu cầu, xác minh, duyệt tách biệt |
| PR-08/PO-08 | Document ID và audit trail | Document ID và audit trail | 100 chiếc, 10.000.000 đồng |
| Partial receipt | GR-81, quantity và status | GR-81, quantity và status | Nhận 60, còn mở 40 |
| Lô/kiện/vị trí | L8, HU-81, A01 | L8, HU-81, A01 | Truy xuất đúng hàng nhận |
| Invoice matching | IV-81 và match result | IV-81 và match result | Đủ điều kiện 6.000.000 đồng |
| Dung sai | Rule/config và negative test | Rule/config và negative test | Không chấp nhận thừa/thiếu số lượng trong nhánh test |
| Công nợ | Ledger/subledger result | Ledger/subledger result | Phát sinh đúng 6.000.000 đồng theo chính sách |
| Báo cáo | Report/export và filter | Report/export và filter | Hiện rõ 60 đã nhận, 40 còn mở |
| Truy vết | User, timestamp, approval history | User, timestamp, approval history | Có thể audit lại toàn bộ bước |

### 6.1. Cách ghi kết quả

Mỗi ô cần có:

- Trạng thái: Pass, Fail, Blocked, Not Run hoặc Document Review.
- Evidence ID/link.
- Version/build và environment.
- Thời gian thực hiện.
- Người thực hiện/reviewer.
- Mô tả sai lệch và tác động.

Nếu một chức năng cần extension, ghi riêng phần chuẩn và phần extension. Nếu thao tác được làm thủ công, ghi rõ effort và rủi ro kiểm soát.

### 6.2. Không suy diễn tính năng từ tên sản phẩm

Không kết luận Odoo hoặc ERPNext có/không có một năng lực chỉ dựa trên tên module, lời giới thiệu hoặc hiểu biết chung. Cần đối chiếu phiên bản, cấu hình, ứng dụng cài thêm, quyền, localization và kết quả thử thực tế.

## 7. Tổ chức test mở rộng sau GR-81

Khi checkpoint đầu được ghi nhận, nhóm có thể chạy các nhánh mở rộng trên cả hai nền tảng. Mỗi nhánh phải có reset riêng, test ID và bộ bằng chứng riêng.

### 7.1. Hoàn tất PO cũ khi nhà cung cấp bị đình chỉ

Ngày 05/06, NCC-08 bị đình chỉ mua mới do đề nghị đổi tài khoản. PO-08 còn 40 chiếc và công nợ đã nhận 6.000.000 đồng.

Kết quả cần kiểm tra:

- Chặn đơn mua mới trong khi giữ nguyên PO-08 đang mở.
- Trưởng mua phê duyệt nhận nốt 40 chiếc.
- Không tự mở lại quyền đặt mới.
- Kế toán khóa thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào 16/06.
- Hồ sơ đổi ngân hàng bị bác; tiếp tục dùng tài khoản cũ đã xác minh.
- Người đề nghị không được tự gỡ khóa.
- Sau khi hoàn tất PO-08, đối chiếu công nợ trước khi ngừng dùng hồ sơ; giữ lịch sử.

Nhánh riêng chỉ chặn IV-81: IV-82 vẫn được đề xuất nếu không còn khóa cấp đối tác. Nhu cầu mới 10 chiếc chỉ chuyển sang NCC-09 sau khi xác nhận chưa có đơn mua thay thế. Không gộp nhánh này với luồng chặn toàn bộ đối tác.

### 7.2. Kiểm tra hóa đơn sai số lượng

Trong nhánh IV-81:

- Số nhận hợp lệ: 60 chiếc.
- Dung sai số lượng: 0.
- Đơn giá: 100.000 đồng.
- Bản nháp 61 chiếc có giá trị 6.100.000 đồng, vượt một chiếc tương ứng 100.000 đồng.

Giữ bản nháp 61 chiếc ở trạng thái chờ xử lý sai lệch. Chỉ ghi bản đúng 60 chiếc, chặn bản trùng cùng nhà cung cấp, số hóa đơn và giá trị. Đây là khóa riêng hóa đơn, độc lập với khóa cấp đối tác.

### 7.3. Quét kho, giao hàng và trả hàng

Khi xác nhận DL-82, máy quét gửi lại cùng tác vụ lấy 25 chiếc. Hệ thống không được trừ kho lần thứ hai.

Sau khi trả 5 chiếc từ DL-82:

| Vị trí/kiện | Số lượng |
| --- | ---: |
| A01 / HU-81 | 10 |
| A02 / HU-82 | 15 |
| A02 / HU-RT08 | 5 |
| **Tổng lô L8** | **30** |

Kiện trả HU-RT08 phải được giữ riêng. Gửi lại RT-08 không tạo kiện hoặc phiếu giảm thứ hai. Nhánh kiểm kê khi tác vụ còn mở phải ghi giờ chốt và hoàn tất đối chiếu trước khi duyệt chênh lệch.

Các phép thử độc lập khác:

- Nếu chỉ lấy được 23 trên yêu cầu 25, còn 2 chiếc mở.
- Nếu đã lấy 25 nhưng khách giảm xuống 20 trước xuất, trả 5 về A02.
- Hai đơn độc lập cùng tuyến có tải 30 kg và 25 kg vượt tải xe 50 kg; nếu nhà vận tải từ chối chuyến hai, giữ 25 kg chờ phân công và cập nhật ETA.

### 7.4. Cước mua và cước giao khách

Cước mua IN-08 là 1.000.000 đồng, phân bổ 10.000 đồng/chiếc trên toàn bộ 100 chiếc, kể cả số đã bán. Không cộng cước giao khách vào giá nhập.

Hai chuyến giao:

| Chuyến | Khối lượng | Cước trước phụ phí | Phụ phí một lần | Tổng hợp lệ |
| --- | ---: | ---: | ---: | ---: |
| FO-81 | 50 kg | 600.000 | 50.000 | 650.000 |
| FO-82 | 25 kg | 400.000 | 50.000 | 450.000 |
| **Tổng** | **75 kg** | **1.000.000** | **100.000** | **1.100.000** |

VC-02 yêu cầu 1.150.000 đồng do lặp một phụ phí. Chỉ chấp nhận 1.100.000 đồng sau điều chỉnh, hạch toán riêng vào chi phí bán hàng và chưa chi.

### 7.5. Đo thời gian giao hàng và độ trễ ghi nhận

Lấy giờ khách nhận thực tế trừ giờ hẹn đã được khách duyệt gần nhất. Số dương là trễ. Mốc ERP nhận phiếu xuất dùng để đo độ trễ ghi nhận của kho, không dùng để tính giờ giao hàng.

| Chuyến | Hẹn đã duyệt | Khách nhận | Kết quả giao |
| --- | --- | --- | --- |
| FO-81 | 10/06 10:00 | 10/06 09:50 | Sớm 10 phút |
| FO-82 | 11/06 11:00 | 11/06 11:20 | Trễ 20 phút |

Khách duyệt dời FO-82 lúc 09:00 ngày 10/06. So với lịch gốc 10/06 11:00, chuyến trễ 24 giờ 20 phút; so với lịch mới đã duyệt, trễ 20 phút. Phiếu xuất DL-82 về ERP ngày 12/06 07:30, sau khi xuất thực tế 11/06 08:30 đúng 23 giờ. Ngày 12/06 lập AR-08 lúc 08:00 rồi nhận RT-08 lúc 10:00.

Giao đúng hạn theo số chiếc trong lịch nhận mua là 60/100 = **60%**: 60 chiếc đợt đầu đúng hạn 04/06, 40 chiếc đợt hai trễ một ngày so với hạn 06/06.

### 7.6. Tín dụng và tranh chấp hạn mức

Đây là tình huống độc lập, không làm thay đổi doanh thu, tồn kho và AR của SO-08.

- Hạn mức KH-08: 13.000.000 đồng.
- Dư nợ cũ: 2.000.000 đồng.
- Chưa có đơn giữ hạn mức.
- SO-CR08 trị giá 12.000.000 đồng làm tổng dự kiến 14.000.000 đồng, vượt 1.000.000 đồng.
- Chặn giao và ghi lý do; nhân viên bán hàng không được tự gỡ.
- Sau khi đối chiếu khoản trả nợ cũ 1.500.000 đồng, trưởng tín dụng kiểm tra và duyệt REL-08.
- Tổng sử dụng sau duyệt: 12.500.000 đồng; hạn mức còn 500.000 đồng.

Khi lập hóa đơn, thay phần giữ hạn mức trên đơn bằng công nợ tương ứng; không tính cả hai lần.

### 7.7. Bán chiếc cuối và xử lý đồng thời

Tình huống riêng tại K01: chỉ còn một chiếc HH-08 khả dụng, chưa giữ chỗ và không cho phép tồn âm. POS-08 và WEB-08 cùng yêu cầu một chiếc lúc 09:00.

- Hệ thống thử chốt giữ chỗ POS-08 trước.
- WEB-08 chờ bổ sung, chưa được giao hoặc thu tiền.
- Sau lần giữ đầu: tồn vật lý 1, đã giữ 1, khả dụng 0.
- Gửi lại POS-08 giữ nguyên trạng thái.
- Xuất cho POS-08 đúng một lần thì tồn về 0.
- Chạy lại từ đầu với WEB-08 chốt trước thì kết quả đổi bên.
- Nếu đơn thắng bị hủy trước xuất, giải phóng đúng một chiếc rồi mới cấp cho đơn chờ.

Đánh giá locking/reservation, transaction isolation, idempotency và audit trail. Không chỉ kiểm tra hai màn hình bán hàng đều tạo đơn thành công.

### 7.8. Mô phỏng ngân hàng PAY-08

Chỉ dùng tệp giả lập trong môi trường thử. Ngày 18/06:

- NV-LAP lập lô gồm P1 trả NCC-08 cho IV-81 và IV-82: 10.000.000 đồng.
- P2 trả VC-01 cho IN-08: 1.000.000 đồng.
- NV-DUYET kiểm tra tổng 11.000.000 đồng và phê duyệt trước khi gửi.
- ACK-08 lúc 09:00 chỉ xác nhận đã nhận tệp; cả hai dòng còn chờ kết quả.
- 09:03 mất phản hồi P1; P2 bị trả do sai mã thụ hưởng.
- 09:10 sao kê BK-81 ghi nợ 10.000.000 đồng cho P1: đối chiếu đúng hai hóa đơn NCC-08, không gửi lại cả lô.
- 10:00 sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2; giữ lịch sử từ chối P2.
- 10:15 BK-82 ghi nợ 1.000.000 đồng cho P2R; gửi lại cùng thông báo không tạo dòng ghi nợ thứ hai.

Kết quả cuối có đúng hai dòng sao kê, tổng chi 11.000.000 đồng. Đối chứng phải kiểm tra ACK, trạng thái ngân hàng, replay và duplicate; không coi ACK nhận file là xác nhận thanh toán.

## 8. Đối chiếu kết quả thương mại của ca chính

Phần này là kết quả tự kiểm tra số liệu của ca TM-08 chính, không cộng các nhánh thử riêng vào.

### 8.1. Mua hàng và giá vốn

- Giá mua: 100 × 100.000 = **10.000.000 đồng**.
- Cước mua: **1.000.000 đồng**.
- Giá nhập đã phân bổ: **11.000.000 đồng**.
- Cước mua phân bổ mỗi chiếc: 1.000.000 / 100 = **10.000 đồng**.
- Giá vốn landed cost mỗi chiếc: **110.000 đồng**.

### 8.2. Doanh thu, hàng trả và tồn cuối

- Bán 75 chiếc × 160.000 = **12.000.000 đồng**.
- Khách trả 5 chiếc, giảm phải thu: 5 × 160.000 = **800.000 đồng**.
- Doanh thu thuần: 12.000.000 − 800.000 = **11.200.000 đồng**.
- Số lượng bán thuần: 75 − 5 = **70 chiếc**.
- Giá vốn thuần: 70 × 110.000 = **7.700.000 đồng**, trong đó 700.000 đồng là cước mua phân bổ cho hàng đã bán.
- Tồn cuối: 100 − 75 + 5 = **30 chiếc**.
- Giá trị tồn cuối: 30 × 110.000 = **3.300.000 đồng**.
- Lãi gộp: 11.200.000 − 7.700.000 = **3.500.000 đồng**.

### 8.3. Chi phí giao hàng, công nợ và tiền

- Cước bán hàng hợp lệ: **1.100.000 đồng**, hạch toán riêng vào chi phí bán hàng.
- Phần còn lại sau cước bán: 3.500.000 − 1.100.000 = **2.400.000 đồng**. Đây là kết quả sau khoản cước bán trong phạm vi ca, chưa phải lợi nhuận ròng sau mọi chi phí khác.
- Phải thu KH-08: 12.000.000 − 800.000 − 8.000.000 = **3.200.000 đồng**.
- Phải trả NCC-08 và VC-01: 0 sau thanh toán.
- Phải trả VC-02: **1.100.000 đồng**, chưa chi.
- Dòng tiền thuần: thu 8.000.000 − chi 11.000.000 = **âm 3.000.000 đồng**.
- Tiền đầu kỳ 20.000.000; tiền cuối kỳ: **17.000.000 đồng**.

### 8.4. Kiểm tra cân đối giản lược

| Tài sản | Triệu đồng | Nguồn vốn/kết quả | Triệu đồng |
| --- | ---: | --- | ---: |
| Tiền | 17,0 | Phải trả VC-02 | 1,1 |
| Phải thu | 3,2 | Vốn đầu kỳ | 20,0 |
| Hàng tồn kho | 3,3 | Kết quả kỳ trong phạm vi ca | 2,4 |
| **Tổng** | **23,5** | **Tổng** | **23,5** |

Hai bên cùng bằng 23.500.000 đồng. Phép kiểm tra này chỉ áp dụng cho sổ cái giản lược của ca chính với các giả định đã nêu.

## 9. Các nhánh độc lập không được cộng vào ca chính

### 9.1. Thuế giả lập

Trong nhánh riêng, thử thuế 10% trên AR-08 và CM-08:

- Thuế đầu ra trên AR-08: **1.200.000 đồng**.
- Phần giảm thuế do CM-08: **80.000 đồng**.
- Tổng phải thu sau trả hàng và trước thu tiền: **12.320.000 đồng**.

Đây là dữ liệu giả lập để kiểm tra cấu hình thuế, không phải căn cứ tính thuế thực tế. Không cộng nhánh này vào ca chính giả định thuế bằng 0.

### 9.2. Giao dịch nội bộ IC-08

Nhánh riêng dùng mã hàng **HH-IC**, không phải HH-08:

- TM01 giao 10 chiếc × 200.000 = **2.000.000 đồng** cho TM02.
- Theo điều kiện thử, quyền kiểm soát chuyển khi giao cho nhà vận tải ngày 30/06.
- TM01 ghi phải thu nội bộ 2.000.000 đồng ngày 30/06.
- Lịch nguồn bên mua chỉ ghi nhận hàng và phải trả ngày 01/07.
- Trước điều chỉnh cuối tháng 6 có 10 chiếc đang chuyển và lệch 2.000.000 đồng giữa hai sổ chi tiết.
- Kế toán TM02 duyệt bút toán bổ sung hàng đang chuyển và phải trả nội bộ cùng 2.000.000 đồng trước khi khóa kỳ.
- Đối chiếu hai bên về chênh lệch 0.
- Ngày 01/07 chuyển hàng đang đi đường sang tồn tại kho.
- Nếu quy trình nhận tự ghi khoản phải trả, hoàn nhập bút toán tạm trước khi ghi nhận chính thức; sau nhận chỉ còn một khoản phải trả 2.000.000 đồng.

Theo dõi IC-08 riêng với KH-08 và HH-08. Đây là nhánh đánh giá intercompany/cut-off, không cộng vào bảng cân đối ca thương mại chính.

### 9.3. Biến thể độc lập về vốn lưu động

Dùng bộ số tổng hợp 30 ngày của toàn công ty, đơn vị triệu đồng; không cộng số PO-08 vào bảng:

| Chỉ tiêu | Đầu kỳ | Cuối kỳ |
| --- | ---: | ---: |
| Phải thu | 80 | 100 |
| Tồn kho | 100 | 140 |
| Phải trả thương mại | 50 | 70 |

Trong cùng kỳ: bán chịu thuần 270, giá vốn 180, mua chịu 220, thu khách 250, chi nhà cung cấp 200, chi lương 60, không có dòng tiền khác. Tiền đầu kỳ 40, cuối kỳ 30. Số dư bình quân là trung bình đầu và cuối kỳ.

Tính theo định nghĩa:

- DSO = 90 × 30 / 270 = **10 ngày**.
- DIO = 120 × 30 / 180 = **20 ngày**.
- DPO dùng mua chịu = 60 × 30 / 220 = **8,18 ngày**.
- CCC = DIO + DSO − DPO = **21,82 ngày**.

Nếu một báo cáo dùng giá vốn làm mẫu số DPO, DPO = 60 × 30 / 180 = **10 ngày**, CCC = **20 ngày**. Phải giải thích khác biệt định nghĩa trước khi kết luận sai dữ liệu. Khi mẫu số bằng 0, kết quả là không xác định.

Hai phép thử độc lập:

- Thu 15 triệu đồng ngày 28 cho khoản đến hạn ngày 28: phải thu cuối kỳ còn 85, DSO còn **9,17 ngày**, tiền cuối kỳ tăng lên 45.
- Dời riêng 10 triệu đồng tiền chi nhà cung cấp sang tháng sau theo thỏa thuận: phải trả cuối kỳ thành 80, DPO thành **8,86 ngày**, tiền cuối kỳ thành 40.

Không cộng các thay đổi này với nhau nếu chưa định nghĩa một kịch bản kết hợp riêng.

## 10. Scorecard đối chứng hai nền tảng

### 10.1. Nhóm tiêu chí

Có thể chia tiêu chí thành:

- **Business fit:** quy trình mua, bán, kho, tài chính và kiểm soát.
- **Functional fit:** chức năng chuẩn, cấu hình và extension cần thiết.
- **Data fit:** master data, transaction data, migration và reconciliation.
- **Integration fit:** API, message, retry, idempotency và đối soát.
- **Security/control:** role, SoD, audit và segregation.
- **Usability/adoption:** trải nghiệm người dùng, đào tạo và độ dễ thao tác.
- **Technology/operations:** hiệu năng, khả dụng, monitoring, backup/restore.
- **Lifecycle:** nâng cấp, hỗ trợ, roadmap, technical debt.
- **Commercial:** TCO, license, implementation và chi phí thay đổi.

### 10.2. Thang điểm

Một thang minh họa:

| Điểm | Diễn giải |
| ---: | --- |
| 0 | Không đáp ứng hoặc chưa có bằng chứng đủ để đánh giá |
| 1 | Đáp ứng rất hạn chế, cần workaround/rủi ro lớn |
| 2 | Đáp ứng một phần, cần cấu hình hoặc thao tác thủ công đáng kể |
| 3 | Đáp ứng yêu cầu với cấu hình/extension có kiểm soát |
| 4 | Đáp ứng tốt, có bằng chứng kiểm thử và effort hợp lý |
| 5 | Đáp ứng đầy đủ, có thể lặp lại, vận hành và nâng cấp được chứng minh |

Nếu chưa kiểm thử, không nên chấm 0 như thể đã thất bại. Ghi **Not assessed** và để trống điểm hoặc áp dụng quy tắc chưa có bằng chứng đã được hội đồng thống nhất.

### 10.3. Tính điểm có trọng số

\[
Weighted\ Score=\sum_{i=1}^{n}(Weight_i \times Score_i)
\]

Tổng trọng số bằng 100%. Chỉ tính điểm khi có bằng chứng và quy tắc chấm thống nhất. Điểm tổng không được bù trừ cho một điều kiện bắt buộc không đạt.

### 10.4. Gate bắt buộc

Trước khi xếp hạng tổng, xác định các gate không được bù điểm:

- Tuân thủ pháp lý và kiểm soát bắt buộc.
- Bảo mật, phân quyền và audit.
- Quy trình nghiệp vụ trọng yếu.
- Toàn vẹn dữ liệu và khả năng đối soát.
- Khả năng phục hồi và vận hành.
- Hỗ trợ phiên bản và lộ trình nâng cấp có thể chấp nhận.

Nếu một nền tảng không đạt gate, ghi rõ điều kiện loại hoặc remediation trước khi cân nhắc tiếp.

## 11. Phân biệt kết quả đã biết và kết quả cần kiểm chứng

Trong dữ kiện TM-08 được giao, có các số liệu và kết quả kỳ vọng của quy trình, nhưng **không có log chạy Odoo, log chạy ERPNext, phiên bản/build cụ thể, báo giá hoặc kết quả upgrade rehearsal**.

Vì vậy:

- Có thể kết luận giá trị nghiệp vụ kỳ vọng ở GR-81 là 60 chiếc đã nhận, 40 chiếc còn mở và hóa đơn đủ điều kiện 6.000.000 đồng.
- Chưa thể kết luận Odoo đạt hay không đạt checkpoint.
- Chưa thể kết luận ERPNext đạt hay không đạt checkpoint.
- Chưa thể xếp hạng nền tảng nào có TCO thấp hơn.
- Chưa thể kết luận nền tảng nào nâng cấp dễ hơn.

Báo cáo phải ghi rõ đây là **expected result từ case**, còn cột actual result phải chờ test evidence. Không tự điền điểm hoặc kết quả cho nền tảng.

## 12. Trình bày kết quả cho ban lãnh đạo

Một bản trình bày tốt trả lời lần lượt:

1. Doanh nghiệp cần quyết định điều gì?
2. Phạm vi và tiêu chí so sánh là gì?
3. Hai nền tảng đã được thử trong cùng điều kiện nào?
4. Kết quả tại checkpoint GR-81 là gì?
5. Bằng chứng nào là hands-on, evidence nào chỉ là tài liệu/demo?
6. Khác biệt nào ảnh hưởng quy trình, dữ liệu, kiểm soát hoặc vận hành?
7. TCO 3–5 năm được tính theo giả định nào?
8. Upgradeability đã được kiểm tra bằng cách nào?
9. Rủi ro, khoảng trống và điều kiện bắt buộc còn lại là gì?
10. Cần quyết định gì và bước tiếp theo là gì?

### 12.1. Cấu trúc slide tham khảo

| Slide | Nội dung |
| --- | --- |
| 1 | Executive decision: quyết định cần xin |
| 2 | Bối cảnh TM01 và mục tiêu lựa chọn |
| 3 | Phạm vi, giả định và phương pháp đối chứng |
| 4 | Kịch bản PO-08/GR-81 và expected result |
| 5 | Kết quả Odoo – evidence, version, gap |
| 6 | Kết quả ERPNext – evidence, version, gap |
| 7 | Scorecard và các gate bắt buộc |
| 8 | TCO 3–5 năm và sensitivity |
| 9 | Upgradeability và technical debt |
| 10 | Rủi ro, dependency và remediation |
| 11 | Khuyến nghị có điều kiện |
| 12 | Quyết định cần phê duyệt và kế hoạch tiếp theo |

### 12.2. Mỗi khác biệt phải gắn tác động

Không chỉ nói “nền tảng A có thêm bước”. Nêu tác động:

- Có làm tăng thời gian xử lý không?
- Có giảm hay tăng lỗi dữ liệu?
- Có tạo kiểm soát tốt hơn không?
- Có cần thêm nhân sự hoặc thao tác thủ công không?
- Có ảnh hưởng upgrade, audit hoặc support không?
- Có làm tăng chi phí vòng đời không?

## 13. Mô hình TCO cho 3–5 năm

### 13.1. Các thành phần chi phí

| Nhóm | Thành phần cần tính |
| --- | --- |
| License/subscription | User, module, edition, environment, storage và add-on |
| Hạ tầng | Cloud/on-prem, database, backup, network, monitoring, DR |
| Triển khai | Discovery, design, configuration, development, project management |
| Migration | Data profiling, cleansing, mapping, load, reconciliation và rehearsal |
| Integration | API, middleware, connector, partner fee và vận hành |
| Customization | Extension, custom code, report, workflow và automation |
| Testing | SIT/UAT/NFR/security, regression và test environment |
| Change/adoption | Training, communication, key user và productivity loss |
| Support | Vendor support, partner, internal team và service desk |
| Upgrade | Assessment, remediation, regression, migration và downtime |
| Compliance/security | Audit, assessment, patching, access review |
| Exit/decommission | Data export, archive, contract exit và legacy retirement |

### 13.2. Công thức

\[
TCO_{N\ years}=Initial\ Cost+\sum_{t=1}^{N}Recurring_t
+Upgrade/Change\ Cost+Internal\ Operating\ Cost+Exit\ Cost
\]

Khi cần so sánh theo giá trị hiện tại:

\[
NPV=\sum_{t=0}^{N}\frac{CashFlow_t}{(1+r)^t}
\]

Trong đó \(r\) là tỷ lệ chiết khấu được Finance thống nhất. Không trộn NPV của một phương án với tổng danh nghĩa của phương án còn lại.

### 13.3. Chi phí trực tiếp và gián tiếp

Ngoài báo giá vendor, cần tính:

- Thời gian nhân sự nội bộ cho thiết kế, test và vận hành.
- Chi phí làm sạch và chuẩn hóa dữ liệu.
- Công sức quản lý nhiều extension.
- Downtime khi nâng cấp/release.
- Công việc đối soát thủ công.
- Đào tạo lại khi giao diện/quy trình đổi.
- Chi phí cơ hội khi release chậm.
- Chi phí xử lý lỗi và khôi phục.

Không tính trùng cùng một khoản ở implementation, customization và support. Mỗi dòng TCO phải có owner, nguồn giá, thời điểm, giả định và cách tính.

### 13.4. Chuẩn hóa phạm vi báo giá

Yêu cầu cả hai nhà cung cấp báo giá theo cùng:

- Số user và nhóm quyền.
- Module/phạm vi quy trình.
- Số pháp nhân/site/kho.
- Số interface và mức lưu lượng.
- Môi trường production/non-production.
- Dữ liệu, storage và retention.
- SLA/support hours.
- Kế hoạch nâng cấp và số lần upgrade trong kỳ.
- Đào tạo, migration và hypercare.

Nếu một báo giá không bao gồm migration hoặc support còn báo giá kia có, không so tổng giá trên trang đầu.

## 14. Phân tích độ nhạy của TCO

TCO phụ thuộc vào giả định. Cần ít nhất ba kịch bản:

- **Base case:** sản lượng, số user và phạm vi theo kế hoạch hiện tại.
- **Growth case:** tăng pháp nhân, giao dịch, user và interface.
- **Stress case:** upgrade cần remediation lớn, phát sinh integration hoặc downtime nhiều hơn dự kiến.

Các biến cần thử:

- Tăng số user và module.
- Tăng storage, message và transaction volume.
- Tăng chi phí support hoặc license.
- Tăng số custom/extension.
- Tăng tần suất nâng cấp.
- Tăng effort regression và migration.
- Thay đổi tỷ giá hoặc điều khoản thương mại nếu báo giá ngoại tệ.

Trình bày khoảng chi phí và biến nhạy cảm, không chỉ một con số chính xác giả tạo.

## 15. Đánh giá khả năng nâng cấp

Khả năng nâng cấp không thể suy ra chỉ từ việc nền tảng có phát hành phiên bản mới. Phải đánh giá khả năng của **giải pháp cụ thể đã cấu hình và mở rộng** tại doanh nghiệp.

### 15.1. Các chiều đánh giá

1. **Version lifecycle:** lịch phát hành, thời gian hỗ trợ, security patch và end-of-support.
2. **Customization footprint:** số lượng và độ sâu của custom code/extension.
3. **Extension mechanism:** cách mở rộng có tuân thủ cơ chế được hỗ trợ không.
4. **API/integration compatibility:** versioning, deprecation và contract change.
5. **Data migration:** schema/data transformation, volume và kiểm tra toàn vẹn.
6. **Configuration portability:** khả năng export/import và so sánh config giữa môi trường.
7. **Regression automation:** mức tự động hóa test và độ bao phủ quy trình.
8. **Dependency management:** thư viện, app, plugin và nhà cung cấp phụ thuộc.
9. **Performance/security:** thay đổi có ảnh hưởng tải, quyền hoặc lỗ hổng không.
10. **Rollback/recovery:** khả năng phục hồi và thời gian gián đoạn.
11. **Vendor/partner support:** ma trận tương thích và trách nhiệm khi lỗi.
12. **Internal capability:** đội ngũ có thể tự đánh giá, thử và vận hành nâng cấp không.

### 15.2. Bằng chứng upgradeability

Yêu cầu từng nền tảng cung cấp:

- Phiên bản hiện tại và phiên bản đích được hỗ trợ.
- Upgrade path và các bước bắt buộc.
- Compatibility matrix cho extension/app/integration.
- Danh sách thành phần cần sửa hoặc loại bỏ.
- Báo cáo thử upgrade trên bản sao dữ liệu có đại diện.
- Regression result theo quy trình trọng yếu.
- Đo thời gian downtime và effort.
- Data validation/reconciliation sau nâng cấp.
- Rollback/recovery rehearsal.
- Hạn hỗ trợ và lịch patch tiếp theo.

Nếu chưa chạy rehearsal, ghi “chưa kiểm chứng bằng thực nghiệm”. Tài liệu vendor là evidence tài liệu, không phải bằng chứng rằng cấu hình riêng của TM01 nâng cấp thành công.

### 15.3. Chỉ số theo dõi

- Upgrade effort (ngày công).
- Elapsed upgrade duration.
- Downtime.
- Số extension không tương thích.
- Số regression test fail.
- Số migration/data exception.
- Tỷ lệ tự động hóa test.
- Số ngày từ khi phiên bản mới được hỗ trợ đến khi doanh nghiệp nâng cấp.
- Chi phí nâng cấp trên mỗi chu kỳ.

## 16. Phản biện: “Nền tảng A có giá license thấp hơn”

**Cách trả lời:** Giá license là một thành phần của TCO. Cần so sánh cùng phạm vi user, module, pháp nhân, môi trường, support, integration, migration, customization và upgrade trong 3–5 năm.

Hỏi lại để làm rõ:

- Giá đã gồm module/add-on cần cho TM-08 chưa?
- Có tính user nội bộ, portal, API hoặc môi trường test không?
- Support và SLA có nằm trong báo giá không?
- Chi phí implementation, data migration và integration tính thế nào?
- Có giới hạn transaction, storage, API hoặc số môi trường không?
- Upgrade và regression do ai thực hiện, tính phí ra sao?

Không bác bỏ giá thấp; yêu cầu chuẩn hóa phạm vi và đưa phần chi phí còn thiếu vào mô hình.

## 17. Phản biện: “Nền tảng A ít tùy biến hơn nên rẻ hơn”

**Cách trả lời:** Ít tùy biến có thể giảm technical debt, nhưng phải kiểm tra xem quy trình chuẩn có đáp ứng nhu cầu thật hay không. Nếu phải dùng spreadsheet, thao tác thủ công hoặc hệ thống vệ tinh để bù gap, chi phí và rủi ro có thể chuyển sang vận hành.

Đánh giá:

- Requirement nào đáp ứng bằng standard?
- Requirement nào cần configuration?
- Gap nào được giải quyết bằng process change?
- Gap nào cần extension/custom code?
- Gap nào được chấp nhận ngoài phạm vi?
- Workaround có tạo kiểm soát thủ công hoặc rủi ro audit không?
- Chi phí duy trì trong các lần upgrade là bao nhiêu?

Mục tiêu là lựa chọn tổ hợp quy trình và nền tảng có chi phí vòng đời hợp lý, không phải tối thiểu hóa số custom bằng mọi giá.

## 18. Phản biện: “Nền tảng này dễ nâng cấp hơn”

**Cách trả lời:** Cần xác định “dễ” bằng số liệu của cấu hình thực tế: upgrade effort, downtime, extension compatibility, regression result, data migration và rollback. Một tuyên bố chung về sản phẩm chưa chứng minh cấu hình TM01 có thể nâng cấp an toàn.

Yêu cầu:

- Upgrade rehearsal trên đúng version hiện tại và version đích.
- Bao gồm extension, integration và báo cáo đang dùng.
- Dùng bản sao dữ liệu đại diện.
- Đo thời gian, lỗi và effort.
- Chạy lại test PO-08/GR-81 và các quy trình trọng yếu.
- Đối soát dữ liệu trước/sau.
- Chứng minh rollback/recovery.

Không kết luận Odoo hay ERPNext dễ nâng cấp hơn khi chưa có bằng chứng version-specific.

## 19. Phản biện: “Vendor sẽ xử lý nâng cấp, doanh nghiệp không cần lo”

**Cách trả lời:** Vendor có thể cung cấp công cụ và dịch vụ, nhưng doanh nghiệp vẫn chịu trách nhiệm về quy trình, dữ liệu, quyền, tích hợp, kiểm thử chấp nhận và quyết định cửa sổ vận hành.

Hợp đồng cần làm rõ:

- Phạm vi upgrade service.
- Thành phần custom do ai sở hữu.
- Trách nhiệm với extension/partner app.
- Hỗ trợ test, migration và rollback.
- SLA khi upgrade thất bại.
- Chi phí ngoài hợp đồng.
- Quyền truy cập dữ liệu và artifact.
- Knowledge transfer và tài liệu sau nâng cấp.

## 20. Phản biện: “Có thể nâng cấp trong một cuối tuần”

**Cách trả lời:** Chỉ chấp nhận con số khi có rehearsal với dữ liệu, extension và integration đại diện. Thời gian cài package không đồng nghĩa thời gian toàn bộ hoạt động nâng cấp.

Phải tính:

- Backup và restore checkpoint.
- Pre-upgrade validation.
- Upgrade technical components.
- Data/schema migration.
- Extension remediation.
- Regression và integration test.
- Business validation/sign-off.
- Cutover communication.
- Rollback reserve.

Nếu chưa có rehearsal, con số là estimate và phải ghi độ tin cậy, giả định và rủi ro.

## 21. Phản biện: “Chức năng chưa có có thể làm thủ công”

**Cách trả lời:** Workaround thủ công chỉ được chấp nhận khi có owner, kiểm soát, giới hạn thời gian và đo effort/risk. Cần tính:

- Số lần thao tác mỗi ngày/tháng.
- Phút công mỗi giao dịch.
- Tỷ lệ lỗi và rework.
- Điểm đối soát thủ công.
- Phụ thuộc vào cá nhân.
- Rủi ro phân quyền và audit.
- Khả năng mở rộng khi tăng giao dịch.

Một workaround có vẻ rẻ ở POC có thể trở thành chi phí vận hành lớn khi mở rộng nhiều pháp nhân.

## 22. Phản biện: “Một demo đã chứng minh đủ”

**Cách trả lời:** Demo hữu ích để khám phá khả năng, nhưng không thay thế test có tiêu chí và dữ liệu kiểm soát. Với TM-08, cần chạy PO-08/GR-81, kiểm tra số lượng nhận 60, còn mở 40, hóa đơn đủ điều kiện 6 triệu và quyền phê duyệt. Phải lưu version, cấu hình, log và người xác nhận.

Nếu vendor điều khiển demo, ghi rõ phần nào do vendor thao tác. Nhóm dự án nên tự chạy lại trên môi trường được cấp.

## 23. Cách trình bày khi chưa đủ dữ liệu để chọn

Không nên tạo kết luận giả để lấp khoảng trống. Dùng bảng sau:

| Câu hỏi | Trạng thái bằng chứng | Việc cần làm |
| --- | --- | --- |
| Odoo có đạt GR-81 không? | Chưa có log test trong dữ liệu bài | Chạy checkpoint GR-81 và lưu evidence |
| ERPNext có đạt GR-81 không? | Chưa có log test trong dữ liệu bài | Chạy cùng script và data |
| Nền tảng nào có TCO thấp hơn? | Chưa có báo giá/effort chuẩn hóa | Thu báo giá cùng scope, dựng TCO 3–5 năm |
| Nền tảng nào dễ nâng cấp hơn? | Chưa có upgrade rehearsal | Thử upgrade trên bản sao và đo effort/downtime |
| Rủi ro nào cần gate? | Xác định từ yêu cầu doanh nghiệp | Duyệt mandatory criteria với owner |

Khuyến nghị ở thời điểm này có thể là **chưa đủ bằng chứng để chọn nền tảng** và đề xuất một vòng POC có giới hạn, thay vì chọn theo cảm tính.

## 24. Mẫu executive summary

~~~text
DECISION REQUIRED
Chọn nền tảng ERP cho phạm vi TM01 hoặc phê duyệt vòng POC tiếp theo.

SCOPE
TM-08, checkpoint PO-08 / HH-08 / GR-81 / IV-81.
Kỳ 06/2026, VND, chính sách hóa đơn theo hàng đã nhận.

EXPECTED RESULT
Đặt 100 chiếc; GR-81 nhận 60; còn mở 40;
IV-81 đủ điều kiện 6.000.000 đồng.

PLATFORM EVIDENCE
Odoo: [Pass/Fail/Not Run + Evidence ID + version]
ERPNext: [Pass/Fail/Not Run + Evidence ID + version]

TCO
3–5 year TCO, assumptions, excluded costs, sensitivity.

UPGRADEABILITY
Supported path, custom footprint, rehearsal, downtime,
regression, data validation and rollback.

RISKS / GAPS
[Mandatory gate, open issue, owner, due date]

RECOMMENDATION
[Select / Conditional / Further POC / Do not proceed]

APPROVALS
Sponsor / Process owner / Finance / IT / Security / Operations
~~~

Mẫu này buộc người trình bày tách expected result khỏi actual platform evidence.

## 25. Quản lý quyết định và điều kiện lựa chọn

Một recommendation cần nêu:

- Phạm vi và giả định.
- Kết quả đã kiểm chứng.
- Điểm chưa kiểm chứng.
- Gate bắt buộc.
- Scorecard và trọng số.
- TCO và độ nhạy.
- Upgrade evidence.
- Rủi ro và mitigation.
- Owner của điều kiện trước hợp đồng/go-live.
- Thời hạn quyết định và bước tiếp theo.

Có thể chọn một nền tảng, chọn có điều kiện hoặc yêu cầu thêm POC. Nếu chưa có bằng chứng về TCO và upgradeability, không nên tuyên bố đã chứng minh phương án tối ưu dài hạn.

## 26. Rủi ro khi đối chứng và trình bày

| Rủi ro | Hệ quả | Kiểm soát |
| --- | --- | --- |
| Khác dữ liệu/phiên bản | So sánh không công bằng | Chốt test baseline |
| Dừng ở các điểm khác nhau | Một bên được kiểm tra ít hơn | Dùng cùng checkpoint |
| Demo bị coi là test | Đánh giá quá cao độ chắc chắn | Gắn evidence class |
| Không reset dữ liệu | Kết quả bị ảnh hưởng bởi lần trước | Snapshot/reset từng nhánh |
| Chỉ so license | TCO thiếu chi phí vòng đời | Chuẩn hóa TCO 3–5 năm |
| Bỏ qua effort nội bộ | Chi phí bị đánh giá thấp | Ghi giờ công và support |
| Không thử upgrade | Rủi ro nâng cấp bị che | Upgrade rehearsal |
| Tính điểm bù cho gate fail | Rủi ro trọng yếu vẫn được chọn | Mandatory gate riêng |
| Gộp nhánh độc lập | Kết quả tài chính sai | Tách test ID và reset |
| Dùng số giả định như actual | Mất độ tin cậy | Gắn nguồn, giả định và trạng thái |
| Chỉ nghe vendor | Thiếu góc nhìn vận hành | Business/IT/Finance tự xác minh |

## 27. Bài tập thực hành

### 27.1. Phần A – Chuẩn bị đối chứng

1. Viết test script cho PO-08/HH-08/GR-81/IV-81.
2. Xác định role và approval separation.
3. Chốt version, environment và data reset cho Odoo/ERPNext.
4. Xác định evidence ID cần lưu.
5. Ghi expected result: 60 đã nhận, 40 còn mở, giá trị đủ điều kiện 6.000.000 đồng.

### 27.2. Phần B – Trình bày kết quả

Sau khi thực hiện test thực tế:

1. Điền actual result và evidence cho từng nền tảng.
2. Ghi khác biệt giữa standard, configuration, extension và manual workaround.
3. Đánh giá tác động tới dữ liệu, kiểm soát và vận hành.
4. Chấm scorecard theo rubric đã duyệt.
5. Đánh dấu tiêu chí Not Run/Blocked, không tự chuyển thành Pass.

### 27.3. Phần C – Trả lời phản biện

Chuẩn bị câu trả lời cho:

- “Vì sao không chọn nền tảng có license thấp hơn?”
- “Nếu ít customization thì tại sao vẫn có TCO cao?”
- “Có bằng chứng nào cho thấy nâng cấp sẽ không làm gián đoạn vận hành?”
- “Vendor nói upgrade tự động, doanh nghiệp còn phải test gì?”
- “Có thể dùng thao tác thủ công thay cho chức năng còn thiếu không?”

Mỗi câu trả lời phải có số liệu, nguồn bằng chứng, giả định và giới hạn. Nếu chưa có dữ liệu, nêu rõ việc cần kiểm chứng.

## 28. Checklist nghiệm thu báo cáo đối chứng

- [ ] Phạm vi, kỳ, tiền tệ và giả định TM-08 được ghi rõ.
- [ ] Odoo và ERPNext dùng cùng PO-08, HH-08 và GR-81.
- [ ] Checkpoint đầu dừng tại GR-81/IV-81.
- [ ] Version, build, environment, configuration và user role được ghi.
- [ ] Expected result 60 nhận, 40 mở và 6.000.000 đồng được nêu chính xác.
- [ ] Actual result có evidence ID, timestamp và người xác nhận.
- [ ] Document review, vendor demo và hands-on test được phân biệt.
- [ ] Các nhánh mở rộng có test ID/reset riêng.
- [ ] Không cộng thuế, intercompany và working capital vào ca chính.
- [ ] Scorecard có rubric, trọng số và mandatory gates.
- [ ] TCO dùng cùng scope, kỳ 3–5 năm và giả định.
- [ ] Chi phí license, implementation, migration, integration, support và upgrade được tính.
- [ ] Chi phí nội bộ, downtime và workaround được xem xét.
- [ ] Upgrade path, extension compatibility, regression và rollback có bằng chứng.
- [ ] Các claim của vendor được phân biệt với kết quả đã xác minh.
- [ ] Defect, gap, risk và điều kiện còn mở có owner/deadline.
- [ ] Recommendation nêu rõ chọn, chọn có điều kiện hay cần POC tiếp.
- [ ] Người quyết định và các approver được xác định.

## 29. Thuật ngữ cần nhớ

| Thuật ngữ | Diễn giải |
| --- | --- |
| Platform comparison | Đối chứng các nền tảng theo cùng tiêu chí |
| POC | Proof of Concept – thử nghiệm chứng minh khả năng |
| Hands-on test | Kiểm thử do nhóm dự án trực tiếp thực hiện |
| Expected result | Kết quả mong đợi theo tiêu chí |
| Actual result | Kết quả quan sát được trong lần thử |
| TCO | Tổng chi phí sở hữu |
| NPV | Giá trị hiện tại ròng |
| Upgradeability | Khả năng nâng cấp có kiểm soát |
| Technical debt | Nợ kỹ thuật tích lũy |
| Regression test | Kiểm thử hồi quy sau thay đổi |
| Mandatory gate | Điều kiện bắt buộc không được bù bằng điểm khác |
| Sensitivity analysis | Phân tích độ nhạy theo giả định |
| Conditional recommendation | Khuyến nghị có điều kiện |

**Kết quả mong đợi:** Một báo cáo đối chứng ERP đáng tin cậy phải cho thấy hai nền tảng được thử trên cùng kịch bản, cùng dữ liệu và cùng tiêu chí; kết quả có thể truy xuất tới bằng chứng; chi phí được tính trên cùng phạm vi vòng đời; khả năng nâng cấp được đánh giá bằng rehearsal và kiểm thử. Khi phản biện được trả lời bằng dữ liệu, giả định minh bạch và giới hạn rõ, ban lãnh đạo có thể đưa ra quyết định phù hợp với lợi ích, rủi ro và năng lực vận hành dài hạn của doanh nghiệp.
