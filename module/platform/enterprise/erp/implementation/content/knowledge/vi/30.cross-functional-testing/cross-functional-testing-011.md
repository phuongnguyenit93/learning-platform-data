# Dựng bảng kết quả kỳ vọng theo từng bước từ lượng nhập kho, hóa đơn đến số dư công nợ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân rã một quy trình thương mại xuyên phòng ban thành các bước kiểm thử có đầu vào, điều kiện, kết quả kỳ vọng và bằng chứng.
2. Dựng bảng expected result theo từng chứng từ và từng lần chuyển trạng thái, từ yêu cầu mua, đơn mua, nhận hàng, hóa đơn đến tồn kho và công nợ.
3. Phân biệt số lượng đặt, số lượng nhận, số lượng xuất, số lượng trả, số lượng còn mở và số lượng khả dụng.
4. Tính giá trị hàng hóa, phân bổ cước mua, giá vốn, doanh thu thuần, giá trị trả hàng, phải thu và phải trả.
5. Kiểm tra thứ tự sự kiện, thời điểm nghiệp vụ, thời điểm hệ thống nhận dữ liệu và thời điểm ghi sổ.
6. Xác định kết quả kỳ vọng khi có giữ khóa nhà cung cấp, xác minh tài khoản ngân hàng, hóa đơn sai lệch, thông điệp gửi lặp và phiếu xuất đến trễ.
7. Phân biệt expected result với actual result; ghi nhận Pass/Fail/Blocked/Inconclusive dựa trên dữ liệu quan sát.
8. Đối soát theo chứng từ, đối tác, kho, tài khoản và thời điểm chốt; không để tổng số đúng che sai lệch chi tiết.
9. Thiết kế bằng chứng cho các bước do mua hàng, kho, vận tải, bán hàng, AP, AR, treasury và kế toán tổng hợp thực hiện.
10. Tách ca chính với các nhánh kiểm thử độc lập về tín dụng, cạnh tranh tồn cuối, thanh toán ngân hàng, thuế, giao dịch nội bộ và vốn lưu động.

Bài thuộc chương **Kiểm thử liên phòng ban** của **ERP_IMPLEMENTATION**. Triển khai ERP cần chứng minh quy trình chạy xuyên các phòng ban và các module liên quan, từ dữ liệu chủ, mua hàng, kho, bán hàng, công nợ, thanh toán đến sổ cái. Một kết quả ở từng màn hình chưa đủ để kết luận quy trình hoàn tất. Ví dụ, nhận hàng đúng số lượng nhưng hóa đơn sai, hoặc hóa đơn được ghi nhận nhưng công nợ và thanh toán không khớp, đều là lỗi đầu-cuối. Bảng kết quả kỳ vọng giúp xác định trước mỗi bước phải tạo ra dữ liệu gì, trạng thái nào được phép, số dư nào thay đổi và bằng chứng nào chứng minh kết quả.

## 1. Mục đích của bảng kết quả kỳ vọng

Bảng kết quả kỳ vọng (Expected Result Matrix) là bảng mô tả trạng thái và giá trị hệ thống phải có sau từng bước của một kịch bản kiểm thử. Bảng này là cầu nối giữa quy trình nghiệp vụ, test case, dữ liệu đầu vào, kiểm soát và kết quả nghiệm thu.

Bảng tốt cần trả lời:
- Bước nào được thực hiện và bởi vai trò nào?
- Dữ liệu/đối tượng nào được dùng?
- Điều kiện trước khi thực hiện là gì?
- Hệ thống phải tạo hoặc cập nhật chứng từ nào?
- Số lượng, đơn giá, giá trị và số dư thay đổi bao nhiêu?
- Trạng thái nào phải được giữ, chuyển hoặc chặn?
- Có side effect nào không được phép xảy ra?
- Bằng chứng nào xác nhận kết quả?
- Nếu actual khác expected thì defect hoặc ngoại lệ được ghi nhận ra sao?

### 1.1. Expected result khác actual result

- **Expected result:** điều kiện được xác định trước từ yêu cầu, quy trình mục tiêu, chính sách và dữ liệu test.
- **Actual result:** điều thực tế quan sát được trong lần chạy cụ thể.
- **Evidence:** chứng từ, log, báo cáo, truy vấn hoặc ảnh chụp có thể kiểm tra để chứng minh actual.
- **Execution status:** kết luận Pass/Fail/Blocked/Inconclusive theo quy tắc đã thống nhất.

Không ghi actual bằng cách chép expected. Nếu expected là 60 chiếc nhưng hệ thống thực tế ghi 59, actual phải ghi 59 và variance -1; không sửa kết quả để khớp.

### 1.2. Phân biệt số lượng nghiệp vụ

Trong quy trình thương mại, cần tách ít nhất các đại lượng:

| Đại lượng | Ý nghĩa |
|---|---|
| Ordered quantity | Số lượng đã đặt trên PO |
| Received quantity | Số lượng kho đã nhận và xác nhận |
| Accepted quantity | Số lượng đạt kiểm tra chất lượng |
| Open PO quantity | Số lượng PO còn phải nhận |
| Available quantity | Số lượng có thể cấp phát sau khi trừ giữ chỗ và loại trạng thái không khả dụng |
| Picked quantity | Số lượng đã lấy khỏi vị trí |
| Shipped quantity | Số lượng đã xuất/giao theo chứng từ |
| Returned quantity | Số lượng khách trả đã được nhận và chấp nhận |
| Net sold quantity | Số lượng giao trừ lượng trả đủ điều kiện |
| Open invoice amount | Số tiền hóa đơn còn mở sau credit memo/receipt/clearing |

Một số lượng có thể đã được pick nhưng chưa ship; một phiếu xuất có thể đã xảy ra ở kho thuê ngoài nhưng chưa được ERP nhận; hàng trả có thể đã được nhận vật lý nhưng chờ kiểm tra. Không gộp các trạng thái này vào một trường “tồn”.

## 2. Cấu trúc bảng expected result

Một bảng chi tiết nên có các cột sau:

| Cột | Nội dung |
|---|---|
| Step ID | Mã bước kiểm thử |
| Process/owner | Quy trình và phòng ban chịu trách nhiệm |
| Input/reference | Dữ liệu, chứng từ và khóa tham chiếu |
| Preconditions | Điều kiện trước bước |
| Action | Hành động thực hiện |
| Expected document/state | Chứng từ/trạng thái kỳ vọng |
| Expected quantity | Số lượng và đơn vị |
| Expected value/balance | Giá trị và số dư |
| Control/assertion | Kiểm soát hoặc điều kiện phải chứng minh |
| Evidence | Bằng chứng cần thu |
| Actual result | Ghi khi chạy thật |
| Status/defect | Pass/Fail/Blocked/Inconclusive và defect |

Không nhất thiết mọi cột đều có dữ liệu ở mọi bước. Nhưng các trường liên quan đến số lượng, tiền, trạng thái và side effect phải được xác định trước.

### 2.1. Viết expected result theo assertion

Ví dụ, sau khi nhận GR-81:
1. PO-08 line HH-08 giảm open quantity từ 100 xuống 40.
2. GR-81 có 60 chiếc, lô L8, kiện HU-81, vị trí A01.
3. Tồn vật lý tăng 60 chiếc.
4. Hóa đơn IV-81 trị giá 6.000.000 VND được ghi nhận theo quy tắc matching.
5. AP open amount với NCC-08 tăng 6.000.000 VND.
6. Không tạo receipt hoặc invoice thứ hai khi cùng tác vụ được gửi lại.

Mỗi assertion có thể cần một nguồn bằng chứng riêng. Một thông báo “Goods receipt posted” không chứng minh được AP, giá trị hàng hoặc không duplicate.

### 2.2. Expected result phải bao gồm điều không được xảy ra

Ví dụ:
- Không được tạo PO mới trong thời gian supplier hold.
- Không được thay tài khoản NCC-08 khi hồ sơ mới chưa xác minh.
- Không được trừ tồn lần thứ hai khi máy quét gửi lại tác vụ DL-82.
- Không được tạo thêm kiện hoặc credit memo khi RT-08 được gửi lại.
- Không được gửi lại cả batch thanh toán khi chỉ một dòng mất phản hồi.
- Không được đưa giao dịch sau cutoff vào snapshot ngày 30/06.

Side effect không mong muốn là một phần của expected result.

## 3. Phạm vi và quy ước ca chính TM-08

Ca chính dùng công ty **TM01**, kho **K01**, tháng **06/2026**, giờ Việt Nam, chốt sổ lúc **23:59 ngày 30/06/2026**. Đơn vị tiền là VND. Hàng **HH-08** tính theo chiếc. Tồn đầu, AR đầu kỳ và AP đầu kỳ đều bằng 0. Thuế, chiết khấu và chênh lệch tỷ giá bằng 0 trong ca chính. Hàng trả lại đủ điều kiện bán.

Các giả định quan trọng:
- Giá mua ban đầu: 100.000 VND/chiếc.
- Cước mua: 1.000.000 VND cho 100 chiếc, phân bổ theo số lượng cho toàn lô, kể cả hàng đã bán.
- Cước giao hàng cho khách không cộng vào giá nhập kho; ghi riêng vào chi phí bán hàng.
- Hóa đơn mua hàng và bán hàng được ghi nhận theo sự kiện nêu trong nhật ký.
- Chỉ các giao dịch của ca chính được đưa vào bảng số dư cuối kỳ; các nhánh thử độc lập phải reset dữ liệu hoặc dùng test dataset riêng.

### 3.1. Dữ liệu chính

| Đối tượng | Dữ kiện |
|---|---|
| Nhà cung cấp | NCC-08, đăng ký mẫu DK08, tài khoản thử TK08 đã xác minh |
| Hồ sơ trùng cần xác minh | NCC-88 cùng DK08 nhưng khai tài khoản khác; chưa được cấp mã |
| Mặt hàng | HH-08, 100 chiếc, đơn giá mua 100.000 VND |
| Đơn mua | PR-08 duyệt 01/06; PO-08 tạo 02/06, 100 chiếc, 10.000.000 VND |
| Nhận lần 1 | GR-81 ngày 04/06: 60 chiếc, HU-81, vị trí A01 |
| Nhận lần 2 | GR-82 ngày 07/06: 40 chiếc, HU-82, vị trí A02 |
| Hóa đơn mua | IV-81: 6.000.000; IV-82: 4.000.000 |
| Đơn bán | SO-08 ngày 09/06: 75 chiếc × 160.000 = 12.000.000 |
| Giao hàng | DL-81: 50 chiếc; DL-82: 25 chiếc |
| Hóa đơn bán | AR-08 ngày 12/06: 12.000.000 |
| Trả hàng | RT-08: 5 chiếc từ DL-82; CM-08: 800.000 |
| Thu tiền | RC-08 ngày 20/06: 8.000.000 |
| Cước mua | IN-08 từ VC-01: 1.000.000 |
| Cước bán | VC-02 được chấp nhận 1.100.000, chưa thanh toán |

### 3.2. Quy tắc phân vai và kiểm soát

- Người yêu cầu tạo/cập nhật hồ sơ nhà cung cấp.
- Người xác minh kiểm tra DK08 và tài khoản qua đầu mối đã đăng ký.
- Trưởng mua phê duyệt quyết định tiếp tục đơn cũ.
- Người mua không tự gỡ hold do mình tạo hoặc đề nghị.
- Kế toán giữ thanh toán độc lập đến khi kiểm soát viên xác minh.
- Kho xác nhận nhận hàng và xuất hàng theo chứng từ.
- AP đối chiếu hóa đơn; Treasury thực hiện thanh toán sau phê duyệt.
- Người đối chiếu ngân hàng không tự tạo và tự xác nhận cùng giao dịch nếu policy yêu cầu độc lập.

Bảng expected result phải nêu rõ vai trò. Nếu đúng dữ liệu nhưng sai người thực hiện hoặc sai người duyệt, bước kiểm thử vẫn có thể FAIL.

## 4. Từ PR-08 đến PO-08: kỳ vọng mua hàng

### 4.1. PR và PO

Ngày 01/06, PR-08 được duyệt cho 100 chiếc HH-08. Ngày 02/06, PO-08 đặt 100 chiếc với NCC-08, tổng 10.000.000 VND.

| Bước | Expected result |
|---|---|
| Tạo PR-08 | Có một yêu cầu mua 100 chiếc HH-08, đúng kho K01 và người yêu cầu |
| Duyệt PR-08 | Người duyệt độc lập được ghi trong approval history; trạng thái Approved |
| Tạo PO-08 | PO tham chiếu PR-08, NCC-08, 100 chiếc × 100.000 = 10.000.000 |
| Kiểm tra open quantity | Trước nhận hàng: 100 chiếc |
| Kiểm tra công nợ | Chưa có invoice: AP phát sinh từ PO bằng 0 |

PO không tự tạo AP nếu quy trình ghi nhận công nợ theo hóa đơn. Không lấy giá trị PO 10 triệu làm số phải trả trước khi invoice được ghi nhận.

### 4.2. Kiểm tra hồ sơ NCC-88 trùng đăng ký

NCC-88 có cùng mã đăng ký DK08 với NCC-08 nhưng khai tài khoản ngân hàng khác. Expected:
- Phát hiện trùng định danh pháp lý.
- Chuyển hồ sơ NCC-88 sang trạng thái xác minh.
- Chưa cấp mã vendor hoạt động hoặc cho phép giao dịch.
- Không thay tài khoản TK08 đã xác minh của NCC-08.
- Người đề nghị không tự xác minh hoặc phê duyệt hồ sơ.
- Lưu lý do, người xử lý và bằng chứng xác minh.

Không tự gộp NCC-88 vào NCC-08 chỉ vì cùng DK08; phải theo quy trình master data và xác minh chủ thể.

## 5. Hold nhà cung cấp và tiếp tục PO cũ

Ngày 05/06, có đề nghị đổi tài khoản ngân hàng. Theo ca chính:
- Đình chỉ mua mới từ NCC-08.
- PO-08 hiện hữu còn 40 chiếc sau GR-81.
- Giữ nguyên nghĩa vụ và lịch sử PO cũ.
- Trưởng mua có thể duyệt tiếp nhận phần còn lại của PO-08 ngày 07/06, nhưng không mở lại quyền đặt đơn mới.
- Kế toán giữ thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào ngày 16/06.
- Đề nghị đổi ngân hàng bị bác; tiếp tục dùng tài khoản cũ TK08 đã xác minh.

### 5.1. Bảng kết quả kỳ vọng

| Assertion | Expected result |
|---|---|
| Supplier status | NCC-08 ở trạng thái hold mua mới từ 05/06 |
| New PO | Đề nghị mua thêm 10 chiếc trước 07/06 bị chặn |
| Existing PO | PO-08 giữ 40 chiếc open sau GR-81 |
| Continuation | Trưởng mua duyệt nhận nốt 40 chiếc của PO-08 |
| Permission | Quyền đặt PO mới vẫn bị chặn |
| Bank detail | Tài khoản TK08 giữ nguyên; không chuyển sang tài khoản chưa xác minh |
| Payment | Thanh toán bị hold tới khi kiểm soát viên xác minh ngày 16/06 |
| Audit | Lưu người đề nghị, người xác minh, người duyệt và lý do từ chối đổi ngân hàng |

Cần phân biệt **supplier-level hold** với **invoice-level hold**. Nhánh thử riêng chỉ chặn IV-81 thì IV-82 vẫn có thể được đề xuất nếu không còn hold cấp đối tác. Trong ca chính, hold cấp đối tác ngăn mua mới và kiểm soát thanh toán theo quy tắc đã nêu; việc tiếp tục PO cũ phải có phê duyệt riêng.

### 5.2. Nhu cầu mới chuyển sang NCC-09

Trong một nhánh độc lập, nhu cầu mua mới 10 chiếc không được chuyển ngay sang NCC-09 chỉ vì NCC-08 đang bị hold. Trước khi tạo đơn thay thế, Procurement phải xác nhận:
- Không có PO thay thế hoặc đơn mua khác đã được tạo cho cùng nhu cầu.
- Phần 40 chiếc còn lại của PO-08 đã được xử lý theo quyết định tiếp tục đơn cũ hoặc đã được đóng đúng quy trình.
- Nhu cầu mới 10 chiếc được tách khỏi cam kết PO-08.
- NCC-09 đã qua kiểm tra master data, điều khoản và phê duyệt cần thiết.

Expected result: chỉ sau khi xác nhận không có đơn mua thay thế/trùng và NCC-09 đủ điều kiện, hệ thống mới cho tạo PO mới. Giữ liên kết tới yêu cầu gốc và lý do chuyển nhà cung cấp; không làm thay đổi PO-08 hoặc công nợ NCC-08. Sau khi PO-08 hoàn tất, đối chiếu công nợ NCC-08 trước khi ngừng sử dụng hồ sơ vendor; giữ lịch sử chứng từ và master data theo chính sách lưu trữ, không xóa hồ sơ để che lịch sử.

## 6. Nhận hàng lần 1: GR-81

Ngày 04/06, kho nhận 60 chiếc HH-08, đạt kiểm tra, vào lô L8, kiện HU-81, vị trí A01.

### 6.1. Expected result theo lượng

- PO-08 ordered quantity: 100.
- GR-81 received/accepted quantity: 60.
- Open PO quantity sau nhận: 100 − 60 = 40.
- Tồn K01/A01/HU-81/L8 tăng 60.
- Tồn tổng HH-08 tăng từ 0 lên 60.
- Giá trị hàng theo giá mua: 60 × 100.000 = 6.000.000 VND.
- Chưa có cước mua được phân bổ ở thời điểm này.

### 6.2. Bảng expected result và actual result

| Trường kiểm tra | Expected | Actual khi chạy |
|---|---:|---|
| PO reference | PO-08 | Ghi nhận thực tế |
| GR document | GR-81, duy nhất một lần | Ghi nhận thực tế |
| Item | HH-08 | Ghi nhận thực tế |
| Quantity accepted | 60 EA | Ghi nhận thực tế |
| Lot/package/location | L8 / HU-81 / A01 | Ghi nhận thực tế |
| PO open quantity | 40 EA | Ghi nhận thực tế |
| Stock quantity | 60 EA | Ghi nhận thực tế |
| Receipt value at purchase price | 6.000.000 VND | Ghi nhận thực tế |
| Duplicate receipt | Không có | Ghi nhận kiểm tra |

Nếu actual nhận 59 hoặc 61 chiếc, không sửa expected. Ghi variance tương ứng, giữ chứng từ và mở defect/ngoại lệ. Nếu máy quét gửi lại cùng GR task, hệ thống không được tăng tồn thêm 60 chiếc.

## 7. Hóa đơn mua IV-81: matching và công nợ

Ngày 04/06, IV-81 có giá trị 6.000.000 VND cho 60 chiếc. Theo ca chính, hóa đơn được chấp nhận và chưa thanh toán.

Expected:
- Invoice IV-81 tham chiếu NCC-08 và PO-08/GR-81.
- Số lượng 60 chiếc, đơn giá 100.000 VND, tổng 6.000.000 VND.
- Matching theo số lượng và giá đạt.
- AP invoice được ghi nhận một lần.
- AP open item NCC-08 tăng 6.000.000 VND.
- Tồn kho không tăng lần thứ hai khi ghi invoice nếu GR đã ghi tăng tồn.
- Không có payment clearing trước khi thanh toán thực tế.

### 7.1. Phân biệt ba tác động

| Sự kiện | Tồn kho | AP |
|---|---:|---:|
| GR-81 | +60 chiếc | 0 |
| IV-81 được ghi nhận | Không tăng thêm số lượng | +6.000.000 |
| Thanh toán IV-81 | Không đổi | Giảm khi clearing |

Nếu hệ thống sử dụng quy trình GR/IR hoặc tài khoản tạm nhận hàng, cần kiểm tra đúng bút toán theo thiết kế tài khoản. Expected result phải mô tả nghiệp vụ và tài khoản theo configuration đã duyệt; không giả định mọi ERP ghi AP trực tiếp tại cùng bước.

## 8. Nhận hàng lần 2: GR-82 và IV-82

Ngày 07/06, sau phê duyệt tiếp tục PO cũ, kho nhận 40 chiếc cùng lô L8 vào HU-82, vị trí A02. IV-82 có giá trị 4.000.000 VND.

### 8.1. Expected result theo PO và kho

| Assertion | Expected result |
|---|---:|
| PO-08 ordered | 100 EA |
| GR-81 cumulative | 60 EA |
| GR-82 | 40 EA |
| Cumulative received | 100 EA |
| Open PO quantity | 0 EA |
| Stock A01 / HU-81 | 60 EA trước khi xuất |
| Stock A02 / HU-82 | 40 EA trước khi xuất |
| Total stock | 100 EA |
| IV-81 | 6.000.000 VND |
| IV-82 | 4.000.000 VND |
| Total AP before payment | 10.000.000 VND |

GR-82 đến ngày 07/06 so với hạn giao lần hai 06/06, nên trễ một ngày. Hàng đạt kiểm tra. Theo số lượng, 60/100 chiếc được giao đúng hạn, tỷ lệ đúng hạn là 60%. Không đánh đồng tỷ lệ giao đúng hạn với tỷ lệ nhận đạt chất lượng: toàn bộ 100 chiếc đều đạt.

### 8.2. Nhánh hóa đơn IV-81 sai lệch 61 chiếc

Đây là nhánh thử riêng, không thay đổi ca chính:
- IV-81 đúng phải là 60 chiếc.
- Bản nháp 61 chiếc vượt một chiếc, tương đương 100.000 VND.
- Tolerance số lượng bằng 0.
- Giữ bản nháp 61 chiếc ở trạng thái chờ xử lý sai lệch.
- Chỉ ghi nhận bản đúng 60 chiếc.
- Chặn bản trùng cùng nhà cung cấp, số hóa đơn và giá trị.
- Không dùng khóa hóa đơn này thay cho supplier-level hold.

Expected result không được cộng bản nháp 61 vào AP chính. Chỉ hóa đơn hợp lệ 60 chiếc được ghi nhận.

## 9. Phân bổ cước mua IN-08

Ngày 15/06, nhận hóa đơn cước mua 1.000.000 VND từ VC-01. Phân bổ cho toàn bộ 100 chiếc, kể cả số đã bán.

\[
\text{Cước mua mỗi chiếc}=\frac{1.000.000}{100}=10.000\text{ VND}
\]

\[
\text{Giá nhập sau phân bổ}=100.000+10.000=110.000\text{ VND/chiếc}
\]

Expected:
- Hóa đơn IN-08 từ VC-01: 1.000.000 VND.
- AP VC-01 tăng 1.000.000 trước thanh toán.
- Cước mua được phân bổ vào giá trị lô L8.
- Tổng landed cost của 100 chiếc: 11.000.000 VND.
- Không phân bổ cước giao hàng cho khách vào giá nhập.
- Không chỉ phân bổ cước vào 30 chiếc cuối kỳ; toàn bộ lô, gồm hàng đã bán, phải nhận phần cước theo rule.

### 9.1. Phân bổ sau khi đã bán và trả hàng

- 75 chiếc đã giao: phần cước 750.000.
- 5 chiếc trả lại đủ điều kiện: hoàn nhập phần giá vốn/cước tương ứng 50.000.
- Net quantity sold: 70 chiếc.
- Cước nằm trong net COGS: 70 × 10.000 = 700.000.
- 30 chiếc tồn cuối kỳ: phần cước còn trong tồn kho 300.000.

Tổng cước mua 1.000.000 = 700.000 trong net COGS + 300.000 trong tồn cuối kỳ.

## 10. SO-08: bán chịu 75 chiếc

Ngày 09/06, bán chịu 75 chiếc HH-08 cho KH-08, giá 160.000 VND/chiếc.

\[
75\times160.000=12.000.000\text{ VND}
\]

Hạn mức còn lại trước khi bán là 13.000.000 VND. Trong ca chính, SO-08 trị giá 12.000.000 nằm trong hạn mức còn lại.

Expected:
- SO-08 có 75 chiếc và giá trị 12.000.000.
- Không bị chặn tín dụng trong ca chính.
- Số lượng được phân bổ giao từ A01 và A02 theo các delivery sau.
- Tồn khả dụng giảm theo lượng giữ chỗ nếu hệ thống có reservation; tồn vật lý chỉ giảm khi issue/ship theo cấu hình.
- Không ghi AR chỉ vì sales order được tạo nếu chính sách ghi nhận AR theo invoice.

### 10.1. Tồn sau khi giữ và giao hàng

Trước giao:
- A01: 60 chiếc.
- A02: 40 chiếc.
- Tổng: 100 chiếc.

Sau giao:
- DL-81 lấy 50 từ A01, còn 10.
- DL-82 lấy 25 từ A02, còn 15.
- Tổng tồn sau giao: 25 chiếc.

Không được lấy 50 chiếc từ A01 và 25 chiếc từ A02 rồi đồng thời trừ thêm 75 ở cấp kho tổng lần nữa. Tồn tổng phải phản ánh cùng một giao dịch, không double-post theo hai cấp.

## 11. DL-81 và DL-82: xuất kho, vận tải và giờ giao nhận

### 11.1. Expected result xuất kho

| Chứng từ | Vị trí nguồn | Quantity | Tồn sau xuất |
|---|---|---:|---:|
| DL-81 | A01 / HU-81 | 50 | A01 còn 10 |
| DL-82 | A02 / HU-82 | 25 | A02 còn 15 |
| Tổng | L8 | 75 | Còn 25 trước trả hàng |

Máy quét gửi lại cùng tác vụ DL-82 gồm 25 chiếc. Expected:
- Hệ thống nhận diện cùng task/reference.
- Không tạo issue lần hai.
- Không trừ tồn thêm 25 chiếc.
- Không tạo delivery document thứ hai.
- Lịch sử resend được lưu.

### 11.2. Phân biệt lịch giao và thời điểm ERP nhận dữ liệu

Đối với giao hàng, dùng:

\[
\text{Delay}=\text{Giờ khách nhận thực tế}-\text{Giờ hẹn đã được khách duyệt gần nhất}
\]

Số dương là trễ; số âm là sớm. Thời điểm ERP nhận phiếu xuất dùng để đo độ trễ dữ liệu, không dùng để tính giờ giao hàng.

| Chuyến | Giờ xuất | Hẹn đầu | Hẹn đã duyệt | Khách nhận | ERP nhận phiếu xuất |
|---|---|---|---|---|---|
| FO-81 | 10/06 08:00 | 10/06 10:00 | 10/06 10:00 | 10/06 09:50 | 10/06 08:05 |
| FO-82 | 11/06 08:30 | 10/06 11:00 | 11/06 11:00 | 11/06 11:20 | 12/06 07:30 |

Kết quả:
- FO-81 sớm 10 phút.
- FO-82 trễ 20 phút theo lịch đã duyệt mới.
- FO-82 trễ 24 giờ 20 phút so với lịch gốc.
- Sự kiện phiếu xuất DL-82 đến ERP sau 23 giờ so với thời điểm xuất thực tế.
- FO-82 được khách duyệt dời lịch lúc 09:00 ngày 10/06.

Không dùng lịch gốc sau khi đã có thay đổi được khách duyệt làm mốc SLA hiện hành. Nhưng phải giữ lịch gốc để phân tích thay đổi và truy vết. Không dùng 12/06 07:30 là giờ giao hàng; đó là thời điểm ERP nhận sự kiện.

### 11.3. Tính tải và cước vận tải

Mỗi chiếc nặng 1 kg; xe tối đa 50 kg.
- FO-81 chở 50 chiếc = 50 kg.
- FO-82 chở 25 chiếc = 25 kg.

Cước trước phụ phí:
- FO-81: 200.000 + 8.000 × 50 = 600.000.
- FO-82: 200.000 + 8.000 × 25 = 400.000.

Phụ phí một lần mỗi chuyến là 50.000:
- FO-81: 650.000.
- FO-82: 450.000.
- Tổng: 1.100.000.

VC-02 yêu cầu 1.150.000 vì lặp một phụ phí 50.000. Expected:
- Chấp nhận 1.100.000 sau điều chỉnh.
- Ghi riêng vào chi phí bán hàng.
- Chưa thanh toán tại cutoff.
- AP VC-02 cuối kỳ 1.100.000.
- Không cộng khoản này vào giá nhập HH-08.

### 11.4. Phiếu xuất từ kho thuê ngoài đến trễ

DL-82 được kho thuê ngoài gửi đến ERP ngày 12/06 07:30, trước khi nhận hàng trả RT-08 lúc 10:00. Expected:
- Dùng ngày xuất thực tế 11/06 và khóa DL-82 để khớp FO-82.
- Không tạo chuyến hoặc phiếu xuất mới.
- Giữ riêng event timestamp và business effective date.
- Kiểm tra số lượng 25 chiếc chỉ được issue một lần.
- Độ trễ 23 giờ được ghi nhận như lỗi/tình huống dữ liệu tích hợp nếu vượt SLA, nhưng không thay đổi ngày giao thực.

## 12. AR-08 và RT-08: hóa đơn bán, trả hàng và credit memo

### 12.1. Lập hóa đơn AR-08

Ngày 12/06 lúc 08:00, sau khi nhận đủ phiếu xuất cho hai lần giao, lập một hóa đơn AR-08 trị giá 12.000.000 VND.

Expected:
- AR-08 tham chiếu SO-08, DL-81 và DL-82.
- Tổng lượng bán trên invoice: 75 chiếc.
- Đơn giá 160.000 VND, tổng 12.000.000.
- AR KH-08 tăng 12.000.000.
- Không lập hai invoice riêng nếu ca chính yêu cầu một hóa đơn.
- Không ghi nhận doanh thu từ SO-08 lần nữa khi AR-08 được tạo nếu thiết kế ghi nhận doanh thu tại invoice.

### 12.2. Trả hàng RT-08

Ngày 12/06 lúc 10:00, khách trả 5 chiếc từ DL-82. Hàng vào kiện mới HU-RT08 tại A02, đủ điều kiện bán lại. CM-08 giảm AR 800.000.

\[
5\times160.000=800.000\text{ VND}
\]

Expected:
- RT-08 tham chiếu DL-82.
- Nhận đúng 5 chiếc lô L8 vào HU-RT08/A02.
- Tồn kho tăng 5 chiếc.
- CM-08 được lập một lần, giảm phải thu 800.000.
- Không tạo kiện hoặc phiếu nhập trả hàng thứ hai khi RT-08 được gửi lại.
- Giá vốn được hoàn nhập 5 × 110.000 = 550.000.
- Net sales giảm 800.000.
- Không xóa AR-08 gốc; lưu liên kết credit memo.

### 12.3. Tồn theo kiện sau trả hàng

| Vị trí/kiện | Số lượng cuối ca |
|---|---:|
| A01 / HU-81 | 10 |
| A02 / HU-82 | 15 |
| A02 / HU-RT08 | 5 |
| **Tổng lô L8** | **30** |

Đối chiếu:
- Nhận ban đầu: 100.
- Xuất bán: 75.
- Nhận trả: 5.
- Tồn cuối: 100 − 75 + 5 = 30.

Phải giữ HU-RT08 tách biệt để truy vết hàng trả, dù hàng đủ điều kiện bán lại.

## 13. RC-08: thu tiền và số dư AR

Ngày 20/06, khách thanh toán 8.000.000 VND, tham chiếu AR-08. Trước thu tiền, sau credit memo:
- AR-08 gốc: 12.000.000.
- CM-08: giảm 800.000.
- Open AR: 11.200.000.

Sau RC-08:
\[
11.200.000-8.000.000=3.200.000
\]

Expected:
- Receipt RC-08 ghi nhận 8.000.000.
- Phân bổ vào AR-08 theo reference.
- Không tạo payment on account nếu đã phân bổ đầy đủ.
- Open AR KH-08 còn 3.200.000.
- Không phân bổ nhầm sang NCC-08 hoặc hóa đơn khác.
- Audit có reference, ngày, số tiền, người ghi nhận và trạng thái clearing.

## 14. Bảng kết quả kỳ vọng xuyên suốt ca chính

Bảng sau là bảng chuẩn để chạy SIT/UAT. Cột Actual được điền từ execution; không điền trước bằng expected.

| Step | Ngày | Bước/owner | Expected document/state | Expected quantity/balance | Actual result/evidence |
|---|---|---|---|---|---|
| 01 | 01/06 | PR-08 / Mua hàng | PR Approved | 100 EA | Ghi khi chạy |
| 02 | 02/06 | PO-08 / Mua hàng | PO Open | 100 EA, 10.000.000 | Ghi khi chạy |
| 03 | 04/06 | GR-81 / Kho | Receipt posted | +60 EA; open PO 40 | Ghi khi chạy |
| 04 | 04/06 | IV-81 / AP | Invoice accepted | AP NCC-08 +6.000.000 | Ghi khi chạy |
| 05 | 05/06 | HOLD-08 / Master Data | Supplier new-buy hold | PO cũ còn 40; new PO blocked | Ghi khi chạy |
| 06 | 07/06 | Release PO cũ / Trưởng mua | Continue existing PO only | Được nhận 40; không mở new-buy | Ghi khi chạy |
| 07 | 07/06 | GR-82 / Kho | Receipt posted | +40 EA; cumulative 100; open PO 0 | Ghi khi chạy |
| 08 | 07/06 | IV-82 / AP | Invoice accepted | AP NCC-08 cumulative +10.000.000 | Ghi khi chạy |
| 09 | 09/06 | SO-08 / Bán hàng | Sales order confirmed | 75 EA × 160.000 = 12.000.000 | Ghi khi chạy |
| 10 | 10/06 | DL-81 / Kho-vận tải | Delivery posted | -50 A01; A01 còn 10 | Ghi khi chạy |
| 11 | 11/06 | DL-82 / Kho-vận tải | Delivery posted once | -25 A02; A02 còn 15 | Ghi khi chạy |
| 12 | 12/06 07:30 | Event DL-82 / Tích hợp | Late event reconciled to DL-82 | Không issue lần hai; data latency 23h | Ghi khi chạy |
| 13 | 12/06 08:00 | AR-08 / AR | One invoice for both deliveries | AR +12.000.000 | Ghi khi chạy |
| 14 | 12/06 10:00 | RT-08 / Kho | Return received once | +5 EA in HU-RT08/A02 | Ghi khi chạy |
| 15 | 12/06 10:00 | CM-08 / AR | Credit memo posted | AR -800.000 | Ghi khi chạy |
| 16 | 15/06 | IN-08 / AP-Costing | Purchase freight capitalized | +1.000.000 allocated; 10.000/EA | Ghi khi chạy |
| 17 | 16/06 | Bank verification / Control | Old TK08 confirmed; change rejected | Supplier account unchanged | Ghi khi chạy |
| 18 | 18/06 | PAY-08 P1 / Treasury | Pay NCC-08 invoices | -10.000.000 AP; one debit | Ghi khi chạy |
| 19 | 18/06 | PAY-08 P2R / Treasury | Pay VC-01 freight invoice | -1.000.000 AP; one debit | Ghi khi chạy |
| 20 | 20/06 | RC-08 / AR-Cash | Receipt allocated | Cash +8.000.000; AR -8.000.000 | Ghi khi chạy |
| 21 | 30/06 | VC-02 / AP | Freight bill adjusted and accepted | AP +1.100.000, unpaid | Ghi khi chạy |
| 22 | 30/06 23:59 | Close / Finance | Main case reconciled | AR 3.200.000; AP 1.100.000; stock 30 EA/3.300.000 | Ghi khi chạy |

## 15. Đối soát số lượng và giá trị tồn cuối kỳ

### 15.1. Số lượng

\[
EndingQty=OpeningQty+Receipts-Shipments+AcceptedReturns
\]

\[
=0+60+40-50-25+5=30\text{ chiếc}
\]

Tồn theo vị trí:
- A01/HU-81: 10.
- A02/HU-82: 15.
- A02/HU-RT08: 5.
- Tổng: 30.

### 15.2. Giá trị

Cước mua được phân bổ:
\[
1.000.000/100=10.000\text{ VND/chiếc}
\]

Landed cost:
\[
100.000+10.000=110.000\text{ VND/chiếc}
\]

Tồn cuối:
\[
30\times110.000=3.300.000\text{ VND}
\]

Net COGS:
\[
(75-5)\times110.000=7.700.000\text{ VND}
\]

Trong đó:
- Giá mua thuần trong giá vốn: 70 × 100.000 = 7.000.000.
- Cước mua phân bổ vào giá vốn: 70 × 10.000 = 700.000.
- Tổng: 7.700.000.

Không đưa 1.100.000 cước giao hàng cho khách vào giá trị tồn hoặc giá vốn hàng mua. Khoản này là chi phí bán hàng riêng.

## 16. Đối soát doanh thu, AR, AP, tiền và kết quả cuối kỳ

### 16.1. Doanh thu và lãi gộp

| Chỉ tiêu | Công thức | Expected |
|---|---|---:|
| Doanh thu bán hàng | 75 × 160.000 | 12.000.000 |
| Hàng bán bị trả lại | 5 × 160.000 | (800.000) |
| Doanh thu thuần | 12.000.000 − 800.000 | 11.200.000 |
| Net COGS | 70 × 110.000 | (7.700.000) |
| Lãi gộp | 11.200.000 − 7.700.000 | 3.500.000 |
| Chi phí vận tải bán hàng | FO-81 + FO-82 | (1.100.000) |
| Còn lại sau cước bán | 3.500.000 − 1.100.000 | 2.400.000 |

“Còn lại sau cước bán” trong bài là kết quả sau khi trừ khoản chi phí vận tải bán hàng được nêu, không phải lợi nhuận ròng sau mọi chi phí hoạt động, thuế và khoản khác.

### 16.2. Công nợ phải thu

| Thành phần | Số tiền |
|---|---:|
| AR-08 | 12.000.000 |
| CM-08 | (800.000) |
| RC-08 | (8.000.000) |
| **Open AR KH-08 cuối kỳ** | **3.200.000** |

### 16.3. Công nợ phải trả

| Đối tượng | Hóa đơn | Thanh toán | AP cuối kỳ |
|---|---:|---:|---:|
| NCC-08 | 10.000.000 | (10.000.000) | 0 |
| VC-01 | 1.000.000 | (1.000.000) | 0 |
| VC-02 | 1.100.000 | 0 | 1.100.000 |
| **Tổng** | **12.100.000** | **(11.000.000)** | **1.100.000** |

Không cộng PO-08 vào AP lần nữa sau khi IV-81 và IV-82 đã ghi nhận. Không cộng IN-08 vào giá trị tồn lần hai ngoài phân bổ landed cost. Cước VC-02 là chi phí bán hàng chưa thanh toán, không phải cước mua.

### 16.4. Tiền và bảng cân đối giản lược

Dòng tiền ca chính:
- Thu khách RC-08: +8.000.000.
- Trả NCC-08: -10.000.000.
- Trả VC-01: -1.000.000.
- VC-02 chưa thanh toán.

Net cash flow: -3.000.000.

\[
Cash_{end}=20.000.000-10.000.000-1.000.000+8.000.000
=17.000.000
\]

Bảng cân đối giản lược:
- Tiền: 17.000.000.
- Phải thu: 3.200.000.
- Hàng tồn: 3.300.000.
- Tổng tài sản trong phạm vi: 23.500.000.

Nguồn tài trợ:
- Phải trả VC-02: 1.100.000.
- Vốn đầu kỳ: 20.000.000.
- Kết quả kỳ sau cước bán: 2.400.000.
- Tổng: 23.500.000.

Hai bên cân. Đây là bảng kiểm soát giản lược theo dữ liệu ca chính, không thay thế toàn bộ báo cáo tài chính và các tài khoản khác của doanh nghiệp.

## 17. Kiểm thử các nhánh ngoại lệ độc lập

Các nhánh dưới đây phải reset dữ liệu sau mỗi lần thử hoặc dùng dataset riêng. Không cộng kết quả vào số dư ca chính TM-08.

### 17.1. Nhánh giữ hóa đơn IV-81

- Chỉ chặn IV-81 ở cấp invoice.
- IV-82 vẫn có thể được đề xuất nếu không có supplier-level hold.
- Kiểm tra 61 chiếc vượt 60 một chiếc, tương ứng 100.000 VND.
- Tolerance quantity bằng 0.
- Bản 61 giữ ở draft/hold; bản đúng 60 mới được post.
- Duplicate cùng supplier, invoice number và amount bị chặn.

### 17.2. Nhánh kho: tách hàng đạt và hàng chờ kiểm

Đặt lại dữ liệu:
- HU-82 có 40 chiếc vật lý.
- Tách 35 chiếc đạt và 5 chiếc chờ kiểm.
- Tổng vật lý vẫn 40.
- Available stock chỉ gồm 35 chiếc đạt; 5 chiếc quality hold không được cấp phát.
- Nếu chỉ pick 23 trên yêu cầu 25, open pick còn 2.
- Nếu đã pick 25 nhưng khách giảm xuống 20 trước xuất, trả 5 về A02 đúng một lần.

Expected result cần tách physical quantity, quality status, available quantity và picked/open quantity.

### 17.3. Nhánh kiểm kê khi tác vụ còn mở

Đặt lại dữ liệu. Nếu tác vụ kho vẫn mở:
- Ghi thời điểm snapshot/cutoff.
- Hoàn tất đối chiếu các giao dịch đang chờ.
- Xác định quantity vật lý, quantity hệ thống và quantity đang giữ.
- Chỉ sau khi đối chiếu mới duyệt adjustment.
- Không vừa đếm vừa post giao dịch không kiểm soát khiến snapshot thay đổi giữa lúc kiểm kê.

### 17.4. Nhánh giới hạn tải xe

Hai đơn độc lập cùng tuyến có tải 30 kg và 25 kg; xe tối đa 50 kg. Expected:
- Không xếp cả 55 kg lên một xe.
- Nếu nhà vận tải từ chối chuyến thứ hai, giữ 25 kg ở trạng thái chờ phân công.
- Cập nhật ETA và thông báo owner.
- Không ghi xuất kho hoặc giao hàng cho phần chưa thực hiện.

### 17.5. Nhánh chặn tín dụng SO-CR08

Đây là nhánh riêng:
- Hạn mức KH-08: 13.000.000.
- Dư nợ cũ: 2.000.000.
- Reservation trước đơn: 0.
- SO-CR08: 12.000.000.
- Exposure dự kiến: 14.000.000.
- Vượt hạn mức: 1.000.000.

Expected:
- Chặn giao hàng và ghi reason.
- Nhân viên bán hàng không tự gỡ hold.
- Sau khi đối chiếu thu nợ cũ 1.500.000, dư nợ cũ còn 500.000.
- Trưởng tín dụng kiểm tra và phê duyệt REL-08.
- Tổng sử dụng sau duyệt: 500.000 + 12.000.000 = 12.500.000.
- Hạn mức còn lại: 500.000.
- Khi hóa đơn được lập, thay reservation bằng AR tương ứng; không tính cả reservation và AR hai lần.

### 17.6. Nhánh bán chiếc cuối đồng thời

Đặt lại dữ liệu:
- K01 chỉ còn 1 chiếc HH-08 khả dụng.
- Chưa có reservation.
- Không cho phép tồn âm.
- POS-08 và WEB-08 cùng yêu cầu một chiếc lúc 09:00.

Expected:
1. Một yêu cầu thắng reservation theo cơ chế atomic; trong lần chạy mẫu POS-08 thắng.
2. WEB-08 chờ bổ sung, chưa được giao hoặc thu tiền.
3. Sau reservation: physical 1, reserved 1, available 0.
4. Retry POS-08 giữ nguyên reservation, không giữ thêm.
5. Xuất POS-08 đúng một lần, physical stock còn 0.
6. Reset và chạy lại với WEB-08 thắng để chứng minh tính công bằng và tính đúng của cơ chế.
7. Nếu đơn thắng bị hủy trước xuất, giải phóng đúng một chiếc rồi mới cấp cho đơn chờ.

Không chạy POS và WEB trên cùng dữ liệu nhiều lần mà không reset; mỗi lần phải ghi execution ID và trạng thái ban đầu.

## 18. PAY-08: bảng expected result cho thanh toán theo từng dòng

PAY-08 là chuỗi thanh toán mô phỏng cho chính các nghĩa vụ đã ghi nhận trong ca chính: P1 thanh toán hóa đơn NCC-08 10.000.000 và P2/P2R thanh toán hóa đơn cước mua VC-01 1.000.000. Đây không phải hóa đơn hoặc khoản phải trả bổ sung. Chỉ dùng tệp giả lập ở môi trường thử; không dùng tài khoản ngân hàng thật.

NV-LAP lập lô:
- P1 trả NCC-08 cho IV-81 và IV-82: 10.000.000.
- P2 trả VC-01 cho IN-08: 1.000.000.
- Tổng lô: 11.000.000.

NV-DUYET kiểm tra và phê duyệt độc lập. File có mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc.

| Giờ | Sự kiện | Expected result |
|---|---|---|
| 09:00 | ACK-08 xác nhận nhận tệp | ACK chỉ xác nhận nhận file; P1 và P2 đều pending |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã thụ hưởng | Tra cứu P1 theo mã gốc; không gửi lại toàn bộ lô; IN-08 vẫn mở |
| 09:10 | BK-81 ghi nợ 10.000.000 cho P1 | Khớp IV-81 + IV-82; chỉ một lần ghi nợ; AP NCC-08 về 0 |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ gồm P2R tham chiếu P2 | Giữ lịch sử P2 bị từ chối; không tạo hóa đơn mới |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; thông báo được gửi lại | Chỉ một dòng ghi nợ P2R; AP VC-01 về 0 |

Kết quả cuối:
- Hai dòng sao kê được ghi nhận: 10.000.000 và 1.000.000.
- Tổng chi: 11.000.000.
- P1 không bị thanh toán lần hai do response mất.
- P2 chỉ được gửi lại sau khi sửa beneficiary, duyệt lô mới và tham chiếu lệnh cũ.
- Gửi lại thông báo BK-82 không tạo thêm bank transaction.
- NV-LAP không tự phê duyệt lô; NV-DUYET là người kiểm tra/phê duyệt.

ACK kỹ thuật không chứng minh ngân hàng đã ghi nợ. Bằng chứng cuối phải có bank statement BK-81/BK-82 và liên kết đúng lệnh, invoice và beneficiary.

## 19. Nhánh thuế giả lập và giao dịch nội bộ

### 19.1. Thuế giả lập

Nhánh này độc lập, áp dụng thuế giả lập 10% trên giá chưa thuế cho AR-08 và CM-08; không dùng làm căn cứ thuế thực tế và không cộng vào ca chính.

- Thuế đầu ra trên AR-08: 12.000.000 × 10% = 1.200.000.
- Thuế giảm theo CM-08: 800.000 × 10% = 80.000.
- AR sau trả hàng, trước thu tiền: 12.000.000 + 1.200.000 − 800.000 − 80.000 = 12.320.000.

Expected:
- Hóa đơn và credit memo tham chiếu đúng.
- Thuế tính trên giá trị chưa thuế theo giả định của nhánh.
- Thuế giảm đi cùng credit memo.
- Không đưa số thuế này vào số dư ca chính vốn giả định thuế bằng 0.
- Người có thẩm quyền xác nhận chính sách thuế thật trước khi dùng trong môi trường nghiệp vụ.

### 19.2. IC-08: giao dịch nội bộ giữa hai pháp nhân

IC-08 là nhánh riêng với mặt hàng HH-IC:
- TM01 giao 10 chiếc × 200.000 = 2.000.000 cho TM02.
- Theo điều kiện thử, quyền kiểm soát chuyển khi TM01 bàn giao cho nhà vận tải ngày 30/06.
- TM01 ghi phải thu nội bộ 2.000.000 ngày 30/06.
- Lịch nguồn của TM02 chỉ ghi nhận hàng và phải trả ngày 01/07.

Trước điều chỉnh cuối tháng:
- Có 10 chiếc đang chuyển.
- Sổ chi tiết hai bên lệch 2.000.000.

Expected trước khóa kỳ:
- Kế toán TM02 phê duyệt bút toán bổ sung hàng đang đi đường và phải trả nội bộ 2.000.000.
- Hai bên đối chiếu chênh lệch về 0.
- Ngày 01/07 chuyển hàng đang đi đường sang tồn kho.
- Nếu quy trình nhận tự tạo AP, hoàn nhập bút toán tạm trước khi ghi nhận chính thức.
- Sau nhận chỉ còn một khoản phải trả nội bộ 2.000.000.
- Theo dõi IC-08 riêng với KH-08 và HH-08.

Không đưa IC-08 vào doanh thu, tồn kho hoặc AR/AP của ca chính TM-08.

## 20. Biến thể độc lập về vốn lưu động

Bảng này dùng số tổng hợp 30 ngày của toàn công ty, đơn vị triệu VND. Không cộng PO-08 hoặc các số của ca chính vào đây.

| Chỉ tiêu | Đầu kỳ | Cuối kỳ |
|---|---:|---:|
| AR | 80 | 100 |
| Inventory | 100 | 140 |
| AP thương mại | 50 | 70 |
| Cash | 40 | 30 |

Trong cùng kỳ:
- Bán chịu thuần: 270.
- Giá vốn: 180.
- Mua chịu: 220.
- Thu khách: 250.
- Chi nhà cung cấp: 200.
- Chi lương: 60.
- Không có dòng tiền khác.
- Số dư bình quân bằng trung bình đầu và cuối kỳ.

### 20.1. Expected KPI

\[
DSO=\frac{(80+100)/2\times30}{270}=10\text{ ngày}
\]

\[
DIO=\frac{(100+140)/2\times30}{180}=20\text{ ngày}
\]

\[
DPO=\frac{(50+70)/2\times30}{220}=8,18\text{ ngày}
\]

\[
CCC=DIO+DSO-DPO=21,82\text{ ngày}
\]

Nếu định nghĩa DPO dùng giá vốn thay vì mua chịu:
\[
DPO=\frac{60\times30}{180}=10\text{ ngày}
\]
Khi đó CCC = 20 ngày. Hai kết quả khác nhau do định nghĩa mẫu số, không tự động là lỗi dữ liệu. Business owner phải duyệt định nghĩa KPI và hiển thị rõ trong báo cáo.

Nếu mẫu số bằng 0, KPI phải hiển thị “không xác định”, không chia cho 0 hoặc hiển thị 0 ngày.

Trong số dư cuối kỳ có 20 triệu hàng không phát sinh luân chuyển trong kỳ. Báo cáo quản trị cần nhận diện riêng lượng/giá trị không luân chuyển để người dùng đánh giá hàng chậm luân chuyển; không tự ý loại số này khỏi công thức DIO nếu định nghĩa KPI đã duyệt yêu cầu tính toàn bộ tồn kho.

### 20.2. Thử thu khoản 15 triệu

Trong số dư cuối kỳ có 15 triệu đến hạn ngày 28 nhưng dự kiến thu tháng sau. Nếu thu ngay ngày 28:
- AR cuối kỳ giảm từ 100 xuống 85.
- Cash cuối kỳ tăng từ 30 lên 45.
- AR bình quân mới = (80 + 85)/2 = 82,5.
- DSO = 82,5 × 30 / 270 = 9,17 ngày.

### 20.3. Thử dời 10 triệu thanh toán nhà cung cấp

Nếu theo thỏa thuận dời 10 triệu chi nhà cung cấp sang tháng sau:
- AP cuối kỳ tăng từ 70 lên 80.
- Cash cuối kỳ tăng từ 30 lên 40.
- AP bình quân mới = (50 + 80)/2 = 65.
- DPO = 65 × 30 / 220 = 8,86 ngày.

Đây là hai phép thử độc lập trên cùng dataset biến thể; không cộng dồn cả hai trừ khi đề bài yêu cầu một scenario kết hợp. Dòng tiền cơ sở của biến thể là 250 − 200 − 60 = -10 triệu, phù hợp tiền giảm từ 40 xuống 30 triệu.

## 21. Bằng chứng cần thu theo từng phòng ban

| Nhóm | Bằng chứng |
|---|---|
| Master Data/Procurement | PR-08, PO-08, hồ sơ NCC-08/NCC-88, trạng thái hold, phê duyệt tiếp tục PO cũ, log xác minh TK08 |
| Warehouse | GR-81/GR-82, HU-81/HU-82/HU-RT08, lot L8, location A01/A02, pick/issue, stock ledger |
| AP/Finance | IV-81/IV-82/IN-08, matching, AP open item, payment clearing, VC-02 invoice và adjustment |
| Sales | SO-08, credit check, DL-81/DL-82, AR-08, CM-08 |
| Logistics | FO-81/FO-82, cân nặng, tải xe, lịch hẹn gốc/mới, POD/giờ khách nhận, cước |
| Integration | Message/task ID, resend count, correlation, mapping, event timestamp, duplicate check |
| AR/Treasury | RC-08, PAY-08, P1/P2/P2R, BK-81/BK-82, clearing và bank statement |
| GL/Close | Inventory valuation, COGS, revenue, AR/AP control, cash, trial balance và closing reconciliation |

### 21.1. Mỗi evidence cần metadata

- Test Case ID và Execution ID.
- Requirement/acceptance criteria.
- Environment/build/configuration version.
- Test data ID và trạng thái trước test.
- User/role và pháp nhân.
- Timestamp/timezone.
- Document ID, source key, target key hoặc message ID.
- Actual value và expected value.
- Evidence reference.
- Người thu và reviewer.

Không lưu tài khoản ngân hàng thật, password, token hoặc dữ liệu cá nhân không cần thiết trong bộ bằng chứng.

## 22. Quy tắc đánh giá Pass/Fail/Blocked/Inconclusive

- **PASS:** tất cả assertion bắt buộc đạt, số lượng/giá trị/trạng thái khớp, không có side effect ngoài dự kiến và evidence đủ.
- **FAIL:** actual khác expected, ví dụ GR-82 tạo 41 chiếc, retry DL-82 trừ tồn lần hai hoặc AR cuối kỳ khác 3.200.000 do sai phân bổ.
- **BLOCKED:** không thể chạy vì môi trường, master data, đối tác hoặc dependency chưa sẵn sàng.
- **INCONCLUSIVE:** đã chạy nhưng chưa đủ bằng chứng, ví dụ P1 timeout và chưa xác minh được ngân hàng đã ghi nợ hay chưa.
- **PARTIAL:** chỉ dùng nếu test design cho phép kết quả từng dòng/từng phần; không dùng để che phần bắt buộc chưa đạt.
- **NOT APPLICABLE:** chỉ dùng khi có lý do và phê duyệt phạm vi.

Nếu tổng AR 3.200.000 đúng nhưng một phần công nợ bị gán sai khách hàng, test vẫn FAIL. Nếu tổng tồn 30 chiếc đúng nhưng A01/A02/HU-RT08 sai, test theo vị trí vẫn FAIL. Nếu ACK-08 nhận tệp nhưng chưa có bank statement, không được kết luận payment đã hoàn tất.

## 23. Test case trọng yếu

| Test ID | Kịch bản | Expected result chính |
|---|---|---|
| TC-TM-01 | Tạo PR-08 và PO-08 | 100 EA, 10.000.000, đúng NCC-08 |
| TC-TM-02 | Nhận GR-81 | 60 EA, open PO 40, tồn A01 60 |
| TC-TM-03 | Ghi IV-81 | AP NCC-08 +6.000.000, không tăng tồn lần hai |
| TC-TM-04 | Hold supplier và tiếp tục PO cũ | New PO bị chặn; PO cũ 40 được duyệt tiếp |
| TC-TM-05 | Nhận GR-82 và IV-82 | Cumulative receipt 100; AP NCC-08 10.000.000 |
| TC-TM-06 | Retry tác vụ DL-82 | Chỉ issue 25 một lần |
| TC-TM-07 | AR-08 và CM-08 | AR +12m, credit -0,8m |
| TC-TM-08 | Retry RT-08 | Chỉ nhận trả 5 một lần, một HU-RT08, một CM |
| TC-TM-09 | Phân bổ cước mua | 10.000/EA; landed cost 110.000/EA |
| TC-TM-10 | RC-08 | AR còn 3.200.000 |
| TC-TM-11 | Đối soát tồn cuối kỳ | 30 EA, trị giá 3.300.000 |
| TC-TM-12 | Đối soát AP cuối kỳ | NCC-08 0, VC-01 0, VC-02 1.100.000 |
| TC-TM-13 | PAY-08 P1 mất response | Tra cứu P1; không gửi lại cả lô; một debit 10m |
| TC-TM-14 | PAY-08 P2 bị reject và sửa | P2R được duyệt; một debit 1m; lịch sử P2 giữ nguyên |
| TC-TM-15 | Đối soát giờ FO-81/FO-82 | -10 phút và +20 phút so lịch mới; latency DL-82 23h |
| TC-TM-16 | Nhánh credit SO-CR08 | Chặn vượt 1m; sau thu 1,5m, sử dụng 12,5m, còn 0,5m |
| TC-TM-17 | Bán chiếc cuối POS/WEB | Một reservation thắng, không âm kho, retry idempotent |
| TC-TM-18 | Nhánh tax | Thuế giả lập 1,2m, credit 80k; tách khỏi ca chính |
| TC-TM-19 | IC-08 | In-transit/AP 2m, hai bên variance 0, không double AP |
| TC-TM-20 | Working capital | DSO 10, DIO 20, DPO 8,18, CCC 21,82 ngày |

## 24. Bài tập thực hành: dựng bảng expected result và đối soát

### Đề bài

Dùng ca chính TM-08:
- PO-08: 100 chiếc × 100.000 VND.
- GR-81: nhận 60 chiếc ngày 04/06.
- GR-82: nhận 40 chiếc ngày 07/06.
- IV-81: 6.000.000 VND.
- IV-82: 4.000.000 VND.
- SO-08: bán 75 chiếc × 160.000 VND.
- DL-81: giao 50 chiếc từ A01.
- DL-82: giao 25 chiếc từ A02.
- AR-08: hóa đơn 12.000.000 VND ngày 12/06.
- RT-08: trả 5 chiếc; CM-08 giảm 800.000 VND.
- RC-08: thu 8.000.000 VND.
- IN-08: cước mua 1.000.000 VND phân bổ cho 100 chiếc.
- VC-02: cước bán được chấp nhận 1.100.000 VND, chưa thanh toán.

**Yêu cầu:**

1. Lập ít nhất 12 dòng expected result từ PR/PO tới close.
2. Tính open PO sau GR-81 và GR-82.
3. Tính tồn cuối theo A01, A02/HU-82 và HU-RT08.
4. Tính landed cost/chiếc, giá trị tồn cuối và net COGS.
5. Tính doanh thu thuần, lãi gộp và phần còn lại sau cước bán.
6. Tính AR và AP cuối kỳ.
7. Tính cash cuối kỳ và kiểm tra bảng cân đối giản lược.
8. Viết ít nhất ba assertion về resend/duplicate.
9. Chỉ ra vì sao thời điểm ERP nhận DL-82 không được dùng làm giờ giao khách.
10. Nêu bằng chứng cần có để ký nghiệm thu.

### Tự đối chiếu

- Open PO sau GR-81: 100 − 60 = 40 chiếc.
- Open PO sau GR-82: 40 − 40 = 0.
- Tồn A01: 60 − 50 = 10.
- Tồn A02/HU-82: 40 − 25 = 15.
- HU-RT08: +5 chiếc trả.
- Tổng tồn: 10 + 15 + 5 = 30.
- Cước mua/chiếc: 1.000.000 / 100 = 10.000.
- Landed cost: 100.000 + 10.000 = 110.000/chiếc.
- Giá trị tồn: 30 × 110.000 = 3.300.000.
- Net COGS: (75 − 5) × 110.000 = 7.700.000.
- Doanh thu thuần: 12.000.000 − 800.000 = 11.200.000.
- Lãi gộp: 11.200.000 − 7.700.000 = 3.500.000.
- Sau cước bán: 3.500.000 − 1.100.000 = 2.400.000.
- AR cuối kỳ: 12.000.000 − 800.000 − 8.000.000 = 3.200.000.
- AP cuối kỳ: NCC-08 0 + VC-01 0 + VC-02 1.100.000 = 1.100.000.
- Cash cuối kỳ: 20.000.000 − 10.000.000 − 1.000.000 + 8.000.000 = 17.000.000.
- Tài sản giản lược: 17.000.000 + 3.200.000 + 3.300.000 = 23.500.000.
- Nguồn vốn giản lược: 1.100.000 + 20.000.000 + 2.400.000 = 23.500.000.

Ba assertion chống duplicate:
1. Máy quét gửi lại DL-82 không làm tồn giảm thêm 25 chiếc và không tạo delivery document thứ hai.
2. RT-08 gửi lại không tạo thêm HU-RT08 hoặc CM-08; quantity return vẫn là 5 và credit memo vẫn 800.000.
3. Thông báo BK-82 gửi lại không tạo debit thứ hai; bank statement chỉ có một dòng P2R 1.000.000.

Giờ ERP nhận DL-82 ngày 12/06 07:30 là thời điểm tích hợp nhận sự kiện, không phải giờ khách nhận hàng. Giờ khách nhận là 11/06 11:20; so với hẹn đã duyệt mới 11/06 11:00 thì trễ 20 phút.

Hồ sơ ký nghiệm thu cần có PR/PO, GR, invoice, stock ledger theo kiện/vị trí, delivery/POD, AR/CM/receipt, AP/payment/bank statement, mapping/correlation, cut-off, reconciliation, role/approval history và sign-off của các owner nghiệp vụ.

## 25. Checklist nghiệm thu bảng kết quả kỳ vọng

1. **Scope:** ca chính và từng nhánh độc lập được đánh dấu rõ?
2. **Preconditions:** số dư đầu, trạng thái master data, quyền và môi trường đã xác định?
3. **Quantity:** ordered/received/accepted/open/available/picked/shipped/returned được tách?
4. **Documents:** PR, PO, GR, invoice, delivery, return, credit memo và receipt liên kết đúng?
5. **Timing:** business date, effective time, event time, posting time và timezone phân biệt?
6. **Supplier hold:** hold cấp đối tác khác hold cấp invoice; PO cũ được xử lý theo phê duyệt?
7. **Matching:** số lượng, đơn giá, tolerance và duplicate invoice được kiểm tra?
8. **Costing:** cước mua phân bổ đúng toàn lô; cước bán tách khỏi inventory?
9. **Inventory:** tồn theo item, lot, HU, location và status khớp?
10. **Sales/AR:** invoice, return, credit memo, receipt và open balance đúng?
11. **AP:** NCC-08, VC-01 và VC-02 được đối chiếu riêng, không double-count?
12. **Payments:** ACK kỹ thuật khác bank debit; resend không tạo thanh toán trùng?
13. **Controls:** requester, verifier, approver, maker và checker tách đúng?
14. **Expected/actual:** actual được ghi từ lần chạy thật, không sao chép expected?
15. **Evidence:** có nguồn có thẩm quyền, ID, timestamp, user, environment và test data?
16. **Reconciliation:** đối soát theo chứng từ/đối tác/vị trí/tài khoản, không chỉ tổng?
17. **Branches:** credit, last unit, tax, IC và working capital không bị cộng nhầm vào ca chính?
18. **Defects:** sai lệch có severity, owner, retest và closure?
19. **Sign-off:** mua hàng, kho, bán hàng, AP/AR, treasury và tài chính ký đúng phạm vi?
20. **Handover:** bảng expected/actual, evidence index và hướng dẫn vận hành được bàn giao?

## Ghi nhớ

Bảng kết quả kỳ vọng phải mô tả rõ điều gì cần xảy ra sau từng bước và điều gì tuyệt đối không được xảy ra. Theo dõi riêng số lượng, giá trị, trạng thái, thời điểm và đối tượng; liên kết PR/PO, GR, invoice, stock, delivery, return, AR/AP và payment. Trong TM-08, 100 chiếc được nhận, 75 chiếc giao, 5 chiếc trả, còn 30 chiếc; landed cost 110.000 đồng/chiếc; tồn cuối 3.300.000; AR cuối 3.200.000; AP cuối 1.100.000. Cước mua nằm trong giá vốn/tồn theo phân bổ, cước bán là chi phí riêng. Các nhánh tín dụng, thanh toán, thuế, giao dịch nội bộ và vốn lưu động phải được kiểm thử độc lập. Actual result chỉ ghi điều đã quan sát và phải có evidence; tổng số đúng không thay thế đối soát theo từng chứng từ, đối tác và vị trí.
