# Phân biệt hoàn tất kỹ thuật, quyết toán và đóng nghiệp vụ của lệnh bảo trì

## 1. Mục tiêu và phạm vi

Trong SAP Functional, lệnh bảo trì liên kết công việc tại thiết bị với vật tư, công nội bộ, dịch vụ mua ngoài và chi phí. Kết thúc sửa chữa tại hiện trường chỉ giải quyết một phần của chuỗi này.

Sau bài học, người học có thể:

- Giải thích riêng ba việc: hoàn tất kỹ thuật, quyết toán chi phí và đóng nghiệp vụ.
- Đọc trạng thái lệnh cùng số dư, dòng chứng từ và cam kết mua hàng để xác định việc còn thiếu.
- Đối chiếu lệnh PM-22 của nhà máy NM01 về đúng 700.000 đồng chuyển đến CC-01.
- Phát hiện đóng lệnh sớm, quyết toán thiếu hoặc ghi chi phí dịch vụ hai lần.

Bài dùng lệnh bảo trì thông thường, thu thập chi phí ở cấp đầu lệnh. Nếu hệ thống dùng gán chi phí ở cấp công đoạn hoặc mô hình bảo trì theo pha, cần xác nhận phạm vi và giao diện trước khi thử. Tên nút, quyền và kiểm soát trạng thái phụ thuộc phiên bản SAP cùng cấu hình. Các bước dưới đây là bài kiểm thử trên dữ liệu giả lập, không phải yêu cầu thao tác trên hệ thống sản xuất.

## 2. Ba câu hỏi phải trả lời độc lập

| Câu hỏi | Việc tương ứng | Bằng chứng chính |
|---|---|---|
| Công việc kỹ thuật thuộc lệnh đã kết thúc chưa? | Hoàn tất kỹ thuật, Technical Completion | Trạng thái TECO và hồ sơ công việc |
| Chi phí đã được chuyển đến đối tượng nhận đúng chưa? | Quyết toán, Settlement | Quy tắc, chứng từ quyết toán, báo cáo đối chiếu |
| Còn nghiệp vụ hoặc chi phí nào cần ghi vào lệnh không? | Đóng nghiệp vụ, Business Completion | Điều kiện đóng đạt và trạng thái CLSD |

**TECO** là trạng thái hoàn tất kỹ thuật. **CLSD** là trạng thái đóng nghiệp vụ. Quyết toán là xử lý chuyển chi phí, cần kiểm bằng chứng từ và số tiền; không coi nó như một nút đổi trạng thái thay thế hai trạng thái trên. Trong quy trình theo pha của SAP S/4HANA, nhãn giao diện có thể là “Technically Complete (Order)” và “Completed (Business)”. [SAP Help: Overview: Reactive Maintenance Process](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2dfa044a255f49e89a3050daf3c61c11/7adc75d41b3149a694f8d0ca8dea820c.html)

Luồng kết thúc điển hình trong bài là:

```text
Hoàn thành công việc
    → TECO
    → bổ sung và đối chiếu chi phí còn thiếu
    → quyết toán đủ về đối tượng nhận
    → kiểm tra điều kiện đóng
    → CLSD
```

Luồng này mô tả lần kết thúc cuối cùng. Không suy ra rằng mọi lần quyết toán đều phải đợi TECO.

## 3. Hoàn tất kỹ thuật: xác nhận kết thúc công việc

TECO thể hiện lệnh đã hoàn thành xét theo bảo trì. Trước khi xác nhận, cần kiểm tra phạm vi công việc, tình trạng bàn giao thiết bị, số liệu kỹ thuật và thông tin xác nhận có liên quan.

TECO hạn chế thay đổi lệnh và giải phóng nhu cầu nguồn lực còn mở. Trong quy trình chuẩn được SAP Learning mô tả, yêu cầu mua chưa chuyển thành đơn mua được đánh dấu xóa; đặt trước vật tư và nhu cầu công suất còn mở được đóng. TECO vẫn có thể cho phép ghi bù xác nhận thời gian, luân chuyển hàng và hóa đơn. Vì vậy không dùng TECO để kết luận rằng chi phí đã đầy đủ. [SAP Learning: Completing Notifications and Orders](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/completing-notifications-and-orders_c6be4198-202f-4b3d-bba7-e2069b460e70)

Khả năng nhận chi phí sau TECO không phải quyền thay đổi tùy ý. Trạng thái người dùng hoặc kiểm soát riêng có thể hạn chế giao dịch. Khi kiểm thử gặp chặn, ghi lại trạng thái và thông báo, không tìm cách bỏ qua kiểm soát.

Thông báo bảo trì và lệnh cũng cần kiểm tra riêng. Việc hoàn tất thông báo đi kèm phụ thuộc lựa chọn thực hiện, công việc còn mở và trạng thái của thông báo. Chỉ nhìn TECO của lệnh chưa đủ để khẳng định mọi thông báo đã hoàn tất. [SAP Help: Technical Completion of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/bac9b65334e6b54ce10000000a174cb4.html)

**Câu hỏi kiểm soát:** “Đã xong sửa chữa nhưng còn chờ nghiệm thu dịch vụ” thuộc lớp kỹ thuật hay lớp chi phí? Trong tình huống PM-22, đó là khoảng trống cần theo dõi sau TECO, trước CLSD.

## 4. Quyết toán: chuyển chi phí đã tập hợp

Lệnh là nơi tập hợp chi phí thực tế. Quyết toán chuyển chi phí đến đối tượng nhận theo quy tắc quyết toán. Đối tượng kỹ thuật như thiết bị là căn cứ tham chiếu, không tự thay thế đối tượng nhận được ghi trong quy tắc.

SAP cho phép quyết toán định kỳ đối với lệnh đáp ứng điều kiện, không nhất thiết chỉ quyết toán một lần lúc kết thúc. Có thể chạy thử để xem lỗi trước khi ghi kết quả. Một lần chạy thành công cũng cần kiểm lại phạm vi kỳ đã xử lý. [SAP Help: Settlement of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/ccc9b65334e6b54ce10000000a174cb4.html)

Trong bài, quy tắc được duyệt nhận toàn bộ chi phí PM-22 về **CC-01**. Khi chuẩn bị bản sao kiểm thử, cần xác nhận:

| Thành phần cần kiểm | Mục tiêu kiểm tra |
|---|---|
| Hồ sơ quyết toán của loại lệnh | Cho phép loại đối tượng nhận cần dùng |
| Quy tắc của PM-22 | Đúng CC-01, tỷ lệ 100%, hiệu lực phù hợp kỳ thử |
| Cấu trúc phân bổ chi phí | Các nhóm chi phí cần xử lý được bao phủ |
| Phạm vi chạy | Đúng PM-22, kỳ và năm tài chính của tháng 06/2026 |
| Dữ liệu đầu vào | Vật tư, công nội bộ và dịch vụ đã được đối chiếu |

Hồ sơ quyết toán, cấu trúc phân bổ và cách tạo quy tắc là những cấu hình SAP cần phân biệt với quy tắc cụ thể trên từng lệnh. Sau quyết toán, lệnh vẫn giữ lịch sử phát sinh để phân tích. Nếu có chi phí bổ sung hợp lệ, có thể cần quyết toán tiếp trước khi đóng nghiệp vụ. [SAP Learning: Settlement](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/settlement_c40717b8-4eb7-4b1d-a659-e1512361b1ca)

Đối với phép đối chiếu đơn giản của bài:

```text
Chi phí ròng phải chuyển
    = chi phí ghi vào lệnh − các khoản hoàn trả/đảo giảm hợp lệ

Số dư lệnh
    = chi phí ròng phải chuyển − số đã quyết toán lũy kế
```

Phải dùng cùng phạm vi lệnh và kỳ khi so hai vế. “Số dư 0” trên một báo cáo lọc thiếu kỳ hoặc thiếu nhóm chi phí không chứng minh đã xử lý hết lệnh.

## 5. Đóng nghiệp vụ: kết thúc khả năng ghi nhận vào lệnh

Theo tài liệu SAP về Business Completion, lệnh cần hoàn tất kỹ thuật, được quyết toán với số dư bằng 0, không còn cam kết đơn mua mở và có dữ liệu liên quan đầy đủ, đúng. Đóng nghiệp vụ ngăn ghi nhận tiếp vào lệnh, kể cả chi phí. Hệ thống kiểm tra số dư và đơn mua còn mở khi thực hiện chức năng này. [SAP Help: Business Completion of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/c3c9b65334e6b54ce10000000a174cb4.html)

Điều kiện số dư 0 là cần thiết, nhưng quyết định đóng còn phải xét việc có chờ chi phí nào nữa không. Chỉ đóng khi lệnh đã quyết toán đầy đủ và không dự kiến nhận thêm chi phí. [SAP Help: Analyzing Costs and Settling the Order](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/e72f747389b340229f7fa343975bfa57/2d32b8ac5466449285b667cf8a02e0d5.html?locale=en-US)

Không đồng nhất CLSD với thanh toán nhà cung cấp. Đối chiếu chi phí trên lệnh và theo dõi công nợ phải trả là hai việc khác nhau. Trong bài này không có dữ liệu thanh toán, nên không kết luận nhà cung cấp đã được trả tiền từ trạng thái PM-22.

## 6. Đề thực hành: kết thúc lệnh PM-22

### 6.1. Dữ liệu được phép dùng

Tình huống độc lập thuộc NM-06, nhà máy **NM01**, tháng **06/2026**, giờ Việt Nam. Bỏ qua thuế; tất cả giá trị tiền là đồng.

- Thiết bị **EQ-01** tại vị trí **FL-01** được bảo trì từ thông báo **BT-22** bằng lệnh **PM-22**.
- Khoảng dừng máy đã duyệt: **12:00–13:00 ngày 22/06/2026**.
- Lệnh đặt trước và xuất **2 phụ tùng**, đơn giá **150.000 đồng/chiếc**, sau đó trả lại kho **1 chiếc**.
- Công nội bộ: **1,5 giờ × 200.000 đồng/giờ**, gồm **30 phút chuẩn bị ngoài giờ dừng máy**.
- Dịch vụ mua ngoài: **250.000 đồng**, được xác nhận **sau hoàn tất kỹ thuật, trước đóng nghiệp vụ**.
- Toàn bộ chi phí được quyết toán về **CC-01**.
- Nếu chi phí dịch vụ đã được ghi khi nghiệm thu thì hóa đơn khớp không được làm tăng chi phí lần thứ hai.
- Không cộng chi phí PM-22 vào lệnh sản xuất đã chốt giá thành. Không trộn số liệu của các nhánh sản xuất, phối trộn hoặc thu hồi vào bài này.

Đề không cung cấp giờ cụ thể của TECO, nghiệm thu dịch vụ hoặc hóa đơn. Chỉ sử dụng quan hệ trước/sau đã cho; không tự tạo thời điểm thực tế cho các chứng từ đó.

### 6.2. Yêu cầu người học

Trước khi đọc lời giải, lập một bảng gồm: sự kiện, bằng chứng cần xem, ảnh hưởng chi phí, trạng thái mong đợi và việc còn mở.

1. Tính chi phí vật tư ròng, công nội bộ và dịch vụ.
2. Giải thích vì sao PM-22 có thể đã TECO trong khi dịch vụ 250.000 chưa được xác nhận.
3. Xác định số tiền cuối cùng chuyển về CC-01 và số dư PM-22 trước, sau quyết toán.
4. Nêu bằng chứng để không tính trùng 250.000 khi hóa đơn khớp xuất hiện.
5. Phân biệt 1 giờ dừng máy với 1,5 giờ công; xác định số nào dùng tính chi phí nhân công.
6. Thiết kế một phép thử đóng sớm và một phép thử quyết toán bổ sung.
7. Đề xuất điều kiện cho phép chuyển CLSD mà không dựa duy nhất vào thông báo “chạy thành công”.

Mỗi phép thử dùng bản sao được khôi phục về trạng thái đầu nhánh. Không cộng các lần thử thành nhiều lần chi phí thực tế.

## 7. Tự đối chiếu: kết quả đúng của PM-22

### 7.1. Tính chi phí theo chứng từ gốc

| Khoản mục | Phép tính | Chi phí ròng PM-22 |
|---|---|---:|
| Xuất phụ tùng | 2 × 150.000 | 300.000 |
| Trả lại kho | 1 × 150.000 | −150.000 |
| Công nội bộ | 1,5 × 200.000 | 300.000 |
| Dịch vụ được xác nhận | Theo giá trị nghiệm thu | 250.000 |
| **Tổng** | **300.000 − 150.000 + 300.000 + 250.000** | **700.000** |

Số lượng phụ tùng tiêu hao ròng là **1 chiếc**. Đặt trước không thay thế bằng chứng xuất kho, và cũng không phải một khoản chi phí cộng thêm.

Tổng giờ công là **1,5 giờ**, gồm chuẩn bị ngoài khoảng dừng máy. Chi phí công là **300.000**, không phải 200.000. Ngược lại, không kéo dài khoảng dừng máy lên 1,5 giờ chỉ vì tổng công bằng 1,5 giờ.

### 7.2. Sổ đối chiếu khi chỉ quyết toán một lần cuối

Bảng này giả định vật tư ròng và toàn bộ công đã ghi trước mốc xem TECO. Đây là cách dựng bản sao để kiểm thử, không bổ sung thời điểm thực tế vào dữ liệu gốc.

| Mốc kiểm tra | Chi phí ròng đã ghi | Đã quyết toán lũy kế | Số dư PM-22 | Kết luận |
|---|---:|---:|---:|---|
| Sau vật tư và công, chưa dịch vụ | 450.000 | 0 | 450.000 | Còn chi phí và xử lý tài chính |
| TECO, dịch vụ vẫn chờ xác nhận | 450.000 | 0 | 450.000 | Xong kỹ thuật, chưa đủ điều kiện đóng |
| Dịch vụ được xác nhận | 700.000 | 0 | 700.000 | Đủ giá trị mẫu để quyết toán |
| Quyết toán toàn bộ về CC-01 | 700.000 | 700.000 | 0 | Kiểm tra tiếp điều kiện đóng |
| CLSD sau khi mọi việc còn mở đã xử lý | 700.000 | 700.000 | 0 | Kết thúc nghiệp vụ |

TECO tự nó không chuyển 450.000 hoặc 700.000 sang CC-01. Chứng từ quyết toán phải chứng minh khoản chuyển đó.

Sau quyết toán, **700.000** là phần CC-01 nhận từ PM-22. Không diễn giải đây là tổng chi phí ròng của cả CC-01, vì bài không cho các bút toán khác tại trung tâm chi phí. Cũng không cộng chi phí phát sinh 700.000 với khoản nhận quyết toán 700.000 để báo cáo tổng bảo trì thành 1.400.000.

### 7.3. Nhánh quyết toán trước khi dịch vụ đến

Khôi phục bản sao, rồi thử quyết toán 450.000 khi vật tư ròng và công đã ghi đầy đủ nhưng dịch vụ còn chờ. Lúc này PM-22 có thể có số dư 0 mà chưa sẵn sàng CLSD.

```text
Lần 1:
  Chi phí đã ghi                    450.000
  Đã quyết toán về CC-01             450.000
  Số dư                                   0

Sau khi ghi dịch vụ:
  Chi phí ròng lũy kế                700.000
  Đã quyết toán lũy kế               450.000
  Số dư cần xử lý tiếp               250.000

Lần quyết toán bổ sung:
  Chuyển thêm về CC-01               250.000
  Đã quyết toán lũy kế               700.000
  Số dư cuối                              0
```

Kết quả cần đạt là **450.000 + 250.000 = 700.000**, không phải chuyển thêm cả 700.000 sau lần đầu. Phải xem chứng từ và số lũy kế, không suy diễn từ số tiền trên một màn hình riêng lẻ.

### 7.4. Kiểm soát hóa đơn khớp sau nghiệm thu

Trong nhánh đã ghi chi phí 250.000 tại nghiệm thu dịch vụ, đối chiếu hóa đơn bằng tham chiếu đến đơn mua và hồ sơ dịch vụ. Kết quả mẫu:

- Giá trị dịch vụ góp vào chi phí PM-22 vẫn là **250.000**.
- Tổng chi phí PM-22 vẫn là **700.000**.
- Hóa đơn có thể tạo hoặc xử lý bút toán công nợ và tài khoản trung gian theo cấu hình, nhưng không tạo thêm một lần chi phí dịch vụ giống hệt.
- Nếu báo cáo lệnh thành **950.000**, cần truy dòng chi phí bị lặp, tham chiếu và cách hạch toán. Không quyết toán thêm 250.000 chỉ để làm số dư trở lại 0.

Bài không có thuế, chênh lệch giá hoặc chênh lệch tỷ giá. Không dùng những khoản không có trong đề để giải thích sai lệch 250.000.

## 8. Trình tự kiểm thử và bằng chứng cần lưu

Chỉ thực hiện trong môi trường kiểm thử được cấp quyền. Không yêu cầu thay cấu hình thật hoặc đóng lệnh thật để hoàn thành bài.

| Bước | Kiểm tra | Bằng chứng đạt |
|---|---|---|
| 1. Nhận diện đối tượng | PM-22, BT-22, EQ-01, FL-01, NM01 | Quan hệ tham chiếu đúng, không lẫn lệnh sản xuất |
| 2. Kiểm tra công việc | Phạm vi hoàn tất, bàn giao, giờ công | Hồ sơ kỹ thuật và xác nhận công có căn cứ |
| 3. Xem TECO | Lịch sử trạng thái, thời điểm hệ thống | Hoàn tất kỹ thuật được ghi; còn theo dõi dịch vụ chờ |
| 4. Đối chiếu vật tư | 2 chiếc xuất, 1 chiếc trả | Các chứng từ đúng PM-22, giá trị ròng 150.000 |
| 5. Đối chiếu công và dịch vụ | 300.000 công, 250.000 dịch vụ | Đủ tham chiếu, không ghi trùng |
| 6. Kiểm tra quy tắc | CC-01, 100%, kỳ phù hợp | Đối tượng nhận đúng phê duyệt |
| 7. Kiểm tra quyết toán | Chạy thử rồi ghi kết quả trong bản sao nếu được phép | Nhật ký không còn lỗi; chứng từ đúng số và đúng nơi nhận |
| 8. Đối chiếu sau quyết toán | PM-22 và khoản CC-01 nhận | Lũy kế 700.000, số dư lệnh 0 |
| 9. Xét đóng nghiệp vụ | Cam kết mua, dữ liệu thiếu, chi phí còn chờ | Không còn việc mở cần ghi vào lệnh |
| 10. Xác minh CLSD | Đọc lại trạng thái và nhật ký | CLSD được lưu, kết quả tài chính vẫn khớp |

Hồ sơ tối thiểu nên ghi mã chứng từ, kỳ ghi sổ, số tiền, tham chiếu PM-22, người kiểm tra và kết quả. Phân biệt ngày công việc, ngày nhập dữ liệu và ngày ghi sổ khi chúng khác nhau.

## 9. Các phép thử lỗi quan trọng

Các kết quả dưới đây là tiêu chí kiểm soát cho bản sao bài tập. Thông báo lỗi cụ thể phụ thuộc hệ thống.

| Phép thử | Dấu hiệu cần phát hiện | Cách xử lý đúng |
|---|---|---|
| Đóng sau TECO, chưa quyết toán | PM-22 còn số dư 700.000 khi mọi chi phí đã ghi | Không coi TECO là hoàn tất tài chính; đối chiếu rồi quyết toán |
| Đóng khi số dư 0 nhưng còn chờ dịch vụ | Đã quyết toán 450.000, dịch vụ 250.000 chưa ghi | Chưa phê duyệt đóng dù một kiểm tra số dư đạt |
| Bỏ qua trả kho | Vật tư thành 300.000, tổng thành 850.000 | Tìm và xử lý đúng chứng từ trả 1 chiếc; không sửa tay tổng chi phí |
| Ghi hóa đơn thành chi phí dịch vụ lần hai | Tổng thành 950.000 | Truy nguồn ghi trùng và xử lý chứng từ theo quy trình |
| Quyết toán nhầm đối tượng nhận | Lệnh hết số dư nhưng CC-01 không nhận đúng 700.000 | Kiểm tra quy tắc và chứng từ; xử lý đảo/điều chỉnh có phê duyệt |
| Còn đơn mua hoặc cam kết mở | Số dư lệnh có thể bằng 0 nhưng hồ sơ mua chưa khép | Đối chiếu lượng, nghiệm thu và phần còn mở với nghiệp vụ mua |
| Dùng 1 giờ để tính công | Công còn 200.000, tổng thành 600.000 | Khôi phục đủ 1,5 giờ có bằng chứng |
| Đưa 700.000 vào lệnh sản xuất đã chốt | Chi phí bảo trì bị tính vào nhánh khác | Giữ riêng PM-22 và đối tượng nhận CC-01 theo đề |

Không tạo chứng từ giả để lấp số dư. Nếu phát hiện chi phí thật bị thiếu sau CLSD, dừng xử lý tự phát, ghi nhận sai lệch và dùng quy trình được phê duyệt để xem xét hủy đóng, ghi bổ sung, quyết toán lại và đóng lại. Không mặc định mọi vai trò đều có quyền mở lại lệnh.

## 10. Checklist quyết định cuối cùng

Trước khi xác nhận kết thúc PM-22, phải trả lời được:

- [ ] Phạm vi kỹ thuật đã hoàn tất và TECO có bằng chứng.
- [ ] Tình trạng BT-22 được kiểm tra riêng, không suy từ trạng thái lệnh.
- [ ] Vật tư tiêu hao ròng 1 chiếc, trị giá 150.000.
- [ ] Công 1,5 giờ trị giá 300.000; không nhầm với giờ dừng máy.
- [ ] Dịch vụ 250.000 đã được xác nhận, không ghi chi phí trùng qua hóa đơn khớp.
- [ ] Tổng chi phí ròng PM-22 là 700.000.
- [ ] Quyết toán lũy kế về đúng CC-01 là 700.000; số dư PM-22 bằng 0.
- [ ] Không còn cam kết mua mở hoặc chi phí dự kiến cần ghi tiếp.
- [ ] Dữ liệu và chứng từ đủ để kiểm tra chéo.
- [ ] CLSD được xác minh sau khi điều kiện đóng đã đạt.

Điểm cốt lõi: **TECO trả lời về công việc; quyết toán trả lời về nơi nhận chi phí; CLSD xác nhận kết thúc nghiệp vụ của lệnh.** Muốn kết luận đúng phải đọc cả trạng thái, số dư và chuỗi chứng từ.

## 11. Phạm vi tài liệu tham chiếu

Các liên kết trong bài là tài liệu chính thức của SAP. Tài liệu SAP ERP giải thích cơ chế lệnh bảo trì truyền thống; SAP Learning và SAP S/4HANA bổ sung cách diễn đạt hiện hành. Khi áp dụng vào hệ thống thử, đối chiếu đúng phiên bản, mô hình xử lý và quyền đang sử dụng. Các số tiền, mã và nhánh kiểm thử PM-22 thuộc dữ liệu NM-06 giả lập, không lấy từ tài liệu SAP.
