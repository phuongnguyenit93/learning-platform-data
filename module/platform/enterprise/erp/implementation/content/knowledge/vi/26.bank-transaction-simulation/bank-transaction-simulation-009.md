# Đối chiếu số tiền ghi nợ trên sao kê với khoản mở của từng nhà cung cấp

## 1. Mục tiêu đối chiếu sao kê với công nợ phải trả

Trong dự án **ERP_IMPLEMENTATION**, doanh nghiệp cần chứng minh khoản tiền thực tế bị ngân hàng ghi nợ đã thanh toán đúng nhà cung cấp, đúng lệnh chi và đúng các hóa đơn đang mở trong ERP. Việc gửi tệp thanh toán thành công hoặc nhận thông báo ngân hàng đã nhận tệp chưa đủ để kết luận công nợ đã được thanh toán. Cần đối chiếu kết quả thực tế trên sao kê với lệnh thanh toán và các khoản phải trả chi tiết.

**Đối chiếu ghi nợ ngân hàng với khoản mở nhà cung cấp** là quá trình liên kết một dòng ghi nợ trên sao kê với một hoặc nhiều khoản phải trả đang mở, xác minh người thụ hưởng, số tiền, tiền tệ, tham chiếu và trạng thái, sau đó ghi nhận hoặc xác nhận việc thanh toán đúng một lần.

Quá trình này cần phân biệt ba đối tượng:

- **Khoản mở AP (Accounts Payable open item):** nghĩa vụ phải trả theo hóa đơn hoặc chứng từ của nhà cung cấp.
- **Lệnh thanh toán:** chỉ thị chi tiền được tạo, duyệt và gửi ngân hàng; có mã lệnh và trạng thái riêng.
- **Dòng sao kê ghi nợ:** bằng chứng ngân hàng đã ghi giảm số dư tài khoản tiền của doanh nghiệp.

Một lệnh có thể thanh toán nhiều hóa đơn của cùng nhà cung cấp. Một lệnh khác có thể bị ngân hàng từ chối và không tạo dòng ghi nợ. Một thông báo sao kê có thể được gửi lại nhiều lần. Vì vậy, đối chiếu phải dựa trên định danh và quan hệ giữa các đối tượng, không chỉ dựa vào số tiền.

Sau bài học, người học có thể:

1. Chuẩn bị danh sách khoản mở AP và lệnh thanh toán được phê duyệt.
2. Đọc các trường quan trọng trên sao kê và xác định dòng ghi nợ.
3. Đối chiếu một khoản ghi nợ với một hoặc nhiều hóa đơn của đúng nhà cung cấp.
4. Phân biệt ACK nhận tệp, trạng thái lệnh thanh toán và bằng chứng ghi nợ thực tế.
5. Xử lý mất phản hồi, từ chối người thụ hưởng, thông báo lặp và khoản chưa khớp.
6. Ghi nhận thanh toán, clearing công nợ và đối soát tài khoản ngân hàng đúng một lần.
7. Lưu bằng chứng và phân công trách nhiệm giữa AP, Treasury, người duyệt và vận hành tích hợp.

## 2. Các đối tượng và trạng thái cần phân biệt

### 2.1. Khoản mở của nhà cung cấp

Khoản mở là nghĩa vụ phải trả chưa được thanh toán hoặc chưa được clearing đầy đủ. Mỗi khoản cần có tối thiểu:

- Nhà cung cấp và pháp nhân mua.
- Số hóa đơn/chứng từ, ngày hóa đơn và ngày đến hạn.
- Tiền tệ, số tiền gốc, số đã thanh toán và số còn mở.
- Tham chiếu PO/GR nếu quy trình yêu cầu.
- Tài khoản AP control, kỳ kế toán và trạng thái.
- Khóa nguồn, mã chứng từ ERP và lịch sử điều chỉnh.

Một nhà cung cấp có thể có nhiều hóa đơn mở. Việc thanh toán phải xác định rõ hóa đơn nào được tất toán, thanh toán một phần hoặc giữ lại.

### 2.2. Lệnh thanh toán

Lệnh thanh toán là yêu cầu chuyển tiền được lập từ một hoặc nhiều khoản AP. Lệnh có thể trải qua các trạng thái:

| Trạng thái | Ý nghĩa |
|---|---|
| Draft | Đang lập, chưa gửi duyệt. |
| Pending approval | Chờ người có thẩm quyền phê duyệt. |
| Approved | Được duyệt, có thể gửi theo lịch. |
| Submitted | Đã gửi tới ngân hàng/gateway. |
| Acknowledged | Ngân hàng/gateway xác nhận đã nhận tệp hoặc yêu cầu theo hợp đồng. |
| Processing | Đang xử lý, chưa có kết quả cuối. |
| Rejected | Bị từ chối, ví dụ sai mã người thụ hưởng. |
| Executed/Settled | Có bằng chứng ngân hàng đã thực hiện theo định nghĩa dịch vụ. |
| Unknown | Đã gửi nhưng chưa xác định được kết quả. |
| Cancelled | Được hủy theo quy trình và xác nhận chưa thực hiện. |

Tên trạng thái phụ thuộc ngân hàng và giao diện tích hợp. Không coi Acknowledged là Executed; hai trạng thái này có ý nghĩa khác nhau.

### 2.3. Dòng sao kê ngân hàng

Dòng sao kê phản ánh giao dịch đã ghi trên tài khoản ngân hàng. Các trường có thể gồm:

- Statement ID, statement line ID và tài khoản ngân hàng.
- Ngày giao dịch, ngày giá trị (value date) và thời điểm nhận dữ liệu.
- Debit/Credit indicator và số tiền.
- Tiền tệ.
- Tên/mã người thụ hưởng hoặc bên đối ứng nếu ngân hàng cung cấp.
- Bank transaction reference, end-to-end reference, payment reference.
- Nội dung diễn giải và mã trạng thái.
- Số dư trước/sau hoặc thông tin đối chiếu theo statement.

Không phải ngân hàng nào cũng cung cấp đầy đủ tên người thụ hưởng, hóa đơn hoặc mã lệnh thanh toán trên sao kê. Khi thiếu trường, cần dùng tham chiếu khác và quy trình xác minh; không tự đoán từ số tiền.

## 3. Mô hình liên kết giữa lệnh chi, sao kê và khoản mở

### 3.1. Quan hệ một-nhiều

Một khoản ghi nợ trên sao kê có thể thanh toán nhiều hóa đơn cùng nhà cung cấp. Ví dụ:

~~~text
Bank debit BK-81: 10.000.000 VND
    └── Payment instruction P1: 10.000.000 VND
          ├── Invoice IV-81 / NCC-08: 6.000.000 VND
          └── Invoice IV-82 / NCC-08: 4.000.000 VND
~~~

Khi đó, tổng các khoản được phân bổ phải bằng số tiền lệnh và số tiền ghi nợ, sau khi xét phí/khấu trừ nếu có quy tắc riêng. Trong tình huống thực hành, không có phí, thuế hoặc chênh lệch tỷ giá nên 6.000.000 + 4.000.000 = 10.000.000 đồng.

### 3.2. Các quan hệ cần truy vết

| Từ đối tượng | Liên kết tới | Mục đích |
|---|---|---|
| AP open item | Supplier/BP | Xác định đúng chủ nợ. |
| AP open item | Payment instruction | Biết hóa đơn nào được đưa vào lệnh chi. |
| Payment instruction | Payment batch | Theo dõi nhóm lệnh được duyệt và gửi. |
| Payment instruction | Bank reference | Liên kết lệnh với giao dịch ngân hàng. |
| Bank statement line | Payment instruction | Xác nhận dòng ghi nợ thuộc lệnh nào. |
| Bank statement line | AP clearing document | Chứng minh công nợ đã được clearing. |
| Statement notification | Statement line ID | Chống xử lý lặp khi ngân hàng gửi lại cùng thông báo. |

### 3.3. Khóa nhận diện không được dùng riêng lẻ

Không dùng một mình số tiền, tên nhà cung cấp hoặc nội dung diễn giải làm khóa đối chiếu. Nhiều hóa đơn có thể cùng số tiền; tên nhà cung cấp có thể viết khác; diễn giải sao kê có thể bị rút gọn.

Nên kết hợp các trường phù hợp:

- Bank account/company.
- Statement ID và statement line ID hoặc bank transaction reference.
- Payment instruction ID và end-to-end reference.
- Supplier ID và beneficiary identity đã xác minh.
- Currency, amount, debit indicator và value date.
- Invoice reference hoặc danh sách open item được lệnh chi phân bổ.

Khóa duy nhất cuối cùng phụ thuộc định dạng sao kê và ngân hàng. Nếu ngân hàng không cung cấp line ID ổn định, dự án phải định nghĩa khóa thay thế và quy tắc chống trùng có kiểm soát.

## 4. Chuẩn bị dữ liệu trước khi đối chiếu

### 4.1. Xác minh hồ sơ nhà cung cấp

Trước khi tạo lệnh chi, kiểm tra:

- Mã nhà cung cấp đã được cấp và thuộc đúng pháp nhân.
- Hồ sơ đăng ký/định danh đã xác minh.
- Người thụ hưởng và tài khoản nhận tiền được xác nhận qua đầu mối đã đăng ký.
- Thay đổi tài khoản ngân hàng có quy trình độc lập, không do người đề nghị tự phê duyệt.
- Trạng thái nhà cung cấp không bị đình chỉ thanh toán.
- Có phân nhiệm giữa người yêu cầu thay đổi, người xác minh và người phê duyệt.

Nếu có hai hồ sơ nhà cung cấp dùng cùng mã đăng ký nhưng khai tài khoản khác nhau, phải chuyển xác minh trước khi cấp mã hoặc thanh toán. Không tự chọn tài khoản mới theo email hoặc nội dung trong hóa đơn.

### 4.2. Xác minh khoản mở AP

Tạo snapshot khoản mở tại mốc đối chiếu:

| Trường | Nội dung cần kiểm tra |
|---|---|
| Supplier ID | Đúng nhà cung cấp đã xác minh. |
| Invoice ID | Số chứng từ duy nhất trong phạm vi nhà cung cấp/pháp nhân. |
| Invoice amount | Số tiền gốc và số còn mở. |
| Currency | Cùng tiền tệ với lệnh chi hoặc có quy tắc quy đổi được duyệt. |
| Due date | Ngày đến hạn và điều kiện thanh toán. |
| Payment block | Có bị khóa do tranh chấp, thay đổi tài khoản hoặc kiểm soát không. |
| Previous payment | Có khoản thanh toán đang xử lý hoặc đã ghi nợ chưa. |
| PO/GR reference | Đã đáp ứng điều kiện mua hàng và nhận hàng chưa. |

Không đưa khoản đang tranh chấp, bị khóa hoặc đã có lệnh thanh toán chưa rõ kết quả vào một lệnh chi mới nếu chưa giải quyết trạng thái trước đó.

### 4.3. Phân biệt nhà cung cấp có tên gần giống

Trong dữ liệu thương mại có thể có NCC-08, hồ sơ đề nghị NCC-88 dùng cùng mã đăng ký mẫu DK08 nhưng khai tài khoản khác. Hồ sơ NCC-88 phải được xác minh; không tự coi là NCC-08 hoặc thay tài khoản của NCC-08. Lệnh thanh toán trong bài thực hành chỉ dành cho NCC-08 với tài khoản đã xác minh.

## 5. Quy tắc ghép dòng sao kê với khoản mở

### 5.1. Thứ tự ưu tiên đối chiếu

Một quy trình đối chiếu an toàn có thể theo thứ tự:

1. Xác định đúng tài khoản ngân hàng và pháp nhân.
2. Xác định dòng là ghi nợ (debit), không phải ghi có hoặc phí khác.
3. Tìm payment reference, end-to-end ID hoặc payment instruction ID.
4. Xác nhận người thụ hưởng/mã nhà cung cấp.
5. Xác nhận tiền tệ và số tiền.
6. Liên kết lệnh thanh toán với các invoice/open item đã được phê duyệt.
7. Kiểm tra ngày giao dịch, value date và trạng thái trước đó.
8. Kiểm tra statement line đã được import/đối chiếu trước chưa.
9. Chỉ sau khi đủ điều kiện mới ghi nhận hoặc xác nhận clearing.

Nếu thiếu reference, có thể dùng tổ hợp các thuộc tính để tạo danh sách ứng viên. Các trường hợp mơ hồ phải chuyển review thủ công, không tự động clearing.

### 5.2. Các kiểu ghép

| Kiểu ghép | Ví dụ | Điều kiện |
|---|---|---|
| Một ghi nợ – một hóa đơn | Debit 1.000.000 cho một invoice 1.000.000. | Đúng supplier, reference, currency và open amount. |
| Một ghi nợ – nhiều hóa đơn | Debit 10.000.000 thanh toán IV-81 6.000.000 và IV-82 4.000.000. | Lệnh chi liệt kê đúng hai invoice và tổng phân bổ khớp. |
| Nhiều ghi nợ – một hóa đơn | Thanh toán một invoice thành nhiều đợt. | Cho phép partial payment và theo dõi số dư còn lại. |
| Một ghi nợ – thanh toán một phần nhiều khoản | Một lệnh chi phân bổ theo nhiều hóa đơn với số tiền từng phần. | Có allocation detail rõ, không vượt open amount. |
| Không có lệnh chi tương ứng | Dòng ghi nợ chưa nhận diện được. | Unmatched; điều tra, không tự tạo chi phí hoặc clearing. |

### 5.3. Quy tắc số tiền

~~~text
Statement debit amount
  = Sum(payment allocations)
  + Bank fee (nếu được ghi riêng theo chính sách)
  + Other approved charges (nếu có)
~~~

Trong bài thực hành PAY-08 không có phí hoặc khoản khấu trừ nên:

- BK-81: 10.000.000 = IV-81 6.000.000 + IV-82 4.000.000.
- BK-82: 1.000.000 = IN-08 1.000.000.
- Tổng ghi nợ duy nhất: 11.000.000 đồng.

Không dùng phí ngân hàng để giải thích chênh lệch nếu sao kê không có dòng phí hoặc chính sách chưa quy định. Nếu có phí, cần tách dòng và hạch toán vào tài khoản phí phù hợp thay vì giảm giá trị thanh toán hóa đơn tùy tiện.

## 6. Tình huống thực hành PAY-08

Nhánh thực hành này dùng riêng mô phỏng thanh toán ngân hàng PAY-08 của công ty thương mại TM01. Ngày giao dịch là **18/06/2026**, tiền tệ **VND**, số tiền tính bằng đồng. Không cộng dồn các tình huống độc lập khác của bộ thực hành.

### 6.1. Các khoản phải trả được đưa vào lệnh

| Payment line | Nhà cung cấp | Hóa đơn | Số tiền | Tình trạng |
|---|---|---|---:|---|
| P1 | NCC-08 | IV-81 | 6.000.000 | Khoản mở AP |
| P1 | NCC-08 | IV-82 | 4.000.000 | Khoản mở AP |
| P2 | VC-01 | IN-08 | 1.000.000 | Khoản mở AP |
| | | **Tổng lô PAY-08** | **11.000.000** | Chờ gửi ngân hàng |

NV-LAP lập lô thanh toán gồm P1 và P2. NV-DUYET kiểm tra tổng **11.000.000 đồng** và phê duyệt trước khi gửi. Mẫu dòng có mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Đây là dữ liệu mô phỏng; không sử dụng thông tin tài khoản thật.

P1 thanh toán hai hóa đơn của cùng NCC-08 bằng một lệnh 10.000.000 đồng. P2 thanh toán IN-08 của VC-01 bằng lệnh 1.000.000 đồng. Khoản phải trả cho VC-02 trị giá 1.100.000 đồng trong dữ kiện thương mại là một nghĩa vụ riêng, chưa được chi trong PAY-08 và không được tự ghép vào P1 hoặc P2.

### 6.2. Nhật ký sự kiện

| Giờ Việt Nam | Sự kiện | Trạng thái cần kiểm tra |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp PAY-08. | P1 và P2 vẫn chờ kết quả thanh toán. |
| 09:03 | Mất phản hồi P1; P2 bị trả do sai mã người thụ hưởng. | P1 chưa rõ kết quả; P2 bị từ chối, chưa được coi là đã ghi nợ. |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1. | Tra cứu P1 theo mã gốc; ghép với IV-81 và IV-82, chỉ ghi nhận một lần. |
| 10:00 | Sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2. | Giữ lịch sử P2 bị từ chối; lệnh mới chỉ chứa khoản IN-08. |
| 10:15 | Sao kê BK-82 ghi nợ 1.000.000 cho P2R; thông báo được gửi lại. | Đối chiếu một dòng ghi nợ duy nhất; thông báo lặp không tạo clearing thứ hai. |

### 6.3. Kết quả cuối cùng

- P1 được xác nhận bằng BK-81: thanh toán IV-81 6.000.000 và IV-82 4.000.000 cho NCC-08.
- P2 bị từ chối do sai mã người thụ hưởng; không được coi là đã thanh toán.
- Sau khi xác minh và sửa mã VC-01, PAY-08R chứa P2R tham chiếu P2 được duyệt và gửi.
- P2R được xác nhận bằng BK-82: thanh toán IN-08 1.000.000 cho VC-01.
- Thông báo BK-82 gửi lặp chỉ là một giao dịch sao kê, không được ghi nợ hoặc clearing hai lần.
- Có đúng hai dòng ghi nợ duy nhất, tổng **11.000.000 đồng**.

## 7. Xử lý P1 khi mất phản hồi nhưng sao kê đã ghi nợ

### 7.1. Trạng thái ban đầu

Lúc 09:03, P1 đã được gửi nhưng mất phản hồi. Không thể kết luận P1 thất bại. Ngân hàng có thể đã xử lý lệnh nhưng phản hồi bị mất trên đường truyền.

Hệ thống phải:

1. Giữ P1 ở trạng thái Unknown/Pending confirmation.
2. Giữ nguyên payment instruction ID và tham chiếu gốc.
3. Không tạo P1 mới và không gửi lại toàn bộ PAY-08.
4. Tra cứu trạng thái ngân hàng theo mã lệnh/reference đã gửi.
5. Đối chiếu sao kê đến khi tìm được BK-81 hoặc có xác nhận cuối từ ngân hàng.

### 7.2. Khi BK-81 xuất hiện

BK-81 ghi nợ 10.000.000 đồng lúc 09:10 và tham chiếu P1. Nhóm vận hành xác minh:

- Đúng tài khoản ngân hàng của TM01.
- Dòng là debit 10.000.000 VND.
- Payment reference khớp P1.
- Người thụ hưởng là NCC-08 đã xác minh.
- P1 đã được duyệt và phân bổ cho IV-81, IV-82.
- Tổng hai hóa đơn bằng đúng 10.000.000 đồng.
- BK-81 chưa được import/clearing trước đó.

Sau khi các kiểm tra đạt, liên kết BK-81 với P1 và hai open item. Cập nhật trạng thái P1 thành Executed/Settled theo hợp đồng ngân hàng và clearing hai hóa đơn đúng một lần.

### 7.3. Không gửi lại P1 chỉ vì mất phản hồi

Nếu gửi lại P1 khi ngân hàng đã ghi nợ, có thể thanh toán NCC-08 lần thứ hai. Việc BK-81 xuất hiện là bằng chứng cần tra cứu và liên kết với lệnh gốc, không phải lý do tạo một lệnh mới.

Nếu sao kê chưa xuất hiện, vẫn phải giữ trạng thái chưa rõ và tra cứu theo thời gian/quy trình đã thỏa thuận. Không tự kết luận thất bại chỉ vì hết thời gian chờ của API.

## 8. Xử lý P2 bị từ chối và lập PAY-08R

### 8.1. Phân biệt từ chối với mất phản hồi

P2 có kết quả rõ ràng lúc 09:03: ngân hàng trả vì sai mã người thụ hưởng. Đây là trạng thái Rejected, khác với P1 chưa rõ kết quả.

Đối với P2:

- Không có dòng ghi nợ được xác nhận.
- IN-08 vẫn là khoản AP mở.
- Giữ mã lỗi và phản hồi từ chối.
- Không tự sửa mã người thụ hưởng bằng thông tin chưa xác minh.

### 8.2. Sửa thông tin và phê duyệt lại

Trước khi gửi lại:

1. Xác minh mã người thụ hưởng VC-01 qua đầu mối đã đăng ký.
2. Lưu bằng chứng xác minh và người thực hiện.
3. Cập nhật dữ liệu thanh toán theo phân nhiệm.
4. Người có thẩm quyền phê duyệt thay đổi và lệnh chi mới.
5. Tạo PAY-08R chỉ gồm P2R, tham chiếu P2 gốc.
6. Giữ lịch sử P2 bị từ chối; không xóa hoặc đổi trạng thái thành thành công.
7. Kiểm tra P2R vẫn phân bổ đúng IN-08 trị giá 1.000.000 đồng.

PAY-08R là lượt gửi lại có kiểm soát cho khoản P2 đã bị từ chối. Nó không tạo hóa đơn mới và không thay đổi nghĩa vụ AP. P2R phải có định danh lệnh mới, nhưng quan hệ với P2 gốc được giữ để truy vết.

### 8.3. Đối chiếu BK-82

Lúc 10:15, BK-82 ghi nợ 1.000.000 đồng cho P2R. Xác minh:

- Người thụ hưởng và tài khoản khớp VC-01 đã xác minh.
- Currency VND, debit amount 1.000.000.
- Payment reference khớp P2R và quan hệ tới P2.
- IN-08 vẫn mở trước khi clearing và chưa được thanh toán bởi lệnh khác.
- Statement line BK-82 chưa được xử lý trước.

Khi đạt, clearing IN-08 đúng một lần. Nếu ngân hàng gửi lại cùng thông báo BK-82, hệ thống nhận diện cùng statement line/reference và trả lại kết quả đã có.

## 9. Đối chiếu một dòng ghi nợ với nhiều hóa đơn

### 9.1. Bảng phân bổ P1

| Dòng sao kê | Lệnh | Nhà cung cấp | Hóa đơn | Phân bổ |
|---|---|---|---|---:|
| BK-81 | P1 | NCC-08 | IV-81 | 6.000.000 |
| BK-81 | P1 | NCC-08 | IV-82 | 4.000.000 |
| **Tổng BK-81** | | | | **10.000.000** |

Một dòng sao kê được liên kết với hai open item. ERP cần lưu allocation detail cho từng hóa đơn, không chỉ lưu tổng 10 triệu trên nhà cung cấp.

### 9.2. Điều kiện cho phép ghép một-nhiều

- Các hóa đơn thuộc cùng nhà cung cấp và đúng pháp nhân.
- Các khoản đã được duyệt đưa vào lệnh P1.
- Currency giống nhau hoặc có quy tắc quy đổi được phê duyệt.
- Tổng phân bổ không vượt số còn mở của từng hóa đơn.
- Tổng phân bổ khớp số tiền ghi nợ theo chính sách.
- Không có hóa đơn bị khóa, tranh chấp hoặc đã được thanh toán.
- Mỗi invoice chỉ được clearing tối đa bằng số tiền còn mở.

### 9.3. Không phân bổ chỉ theo tổng nhà cung cấp

Nếu NCC-08 có nhiều hóa đơn với tổng công nợ lớn hơn 10 triệu, không thể tự phân bổ BK-81 vào hóa đơn đến hạn lâu nhất trừ khi lệnh chi hoặc chính sách cho phép. Trong PAY-08, P1 đã xác định rõ IV-81 và IV-82; vì vậy allocation phải theo đúng hai hóa đơn này.

## 10. Chống xử lý lặp khi sao kê được gửi lại

### 10.1. Các loại lặp khác nhau

- **Lặp thông báo:** cùng một statement line được gửi lại bởi ngân hàng hoặc connector.
- **Lặp import:** cùng file sao kê được import nhiều lần.
- **Lặp lệnh:** cùng một payment instruction được gửi lại.
- **Lặp clearing:** cùng một AP open item bị đánh dấu thanh toán nhiều lần.

Đây là các vấn đề khác nhau, cần khóa và kiểm tra ở từng tầng.

### 10.2. Khóa chống trùng statement line

Ưu tiên dùng statement ID + statement line ID hoặc bank transaction reference ổn định trong phạm vi tài khoản. Nếu không có ID ổn định, cần tạo fingerprint từ các trường đã được ngân hàng bảo đảm đủ phân biệt, ví dụ:

- Bank account và statement sequence.
- Debit/credit indicator.
- Amount/currency.
- Booking date/value date.
- Payment reference và đối tác.

Fingerprint chỉ là phương án thay thế cần được kiểm thử. Không dùng riêng số tiền và ngày vì hai giao dịch hợp lệ có thể cùng số tiền trong một ngày.

### 10.3. Xử lý thông báo BK-82 lặp

Khi thông báo BK-82 được gửi lại:

1. Tra cứu statement line ID hoặc bank reference đã lưu.
2. Nếu BK-82 đã được xác minh và clearing IN-08, trả lại kết quả đã xử lý.
3. Không tạo bank transaction thứ hai.
4. Không tạo payment P2R mới.
5. Không clearing IN-08 lần thứ hai.
6. Ghi nhận thời điểm nhận thông báo lặp và correlation ID để audit.

### 10.4. Cùng khóa nhưng nội dung khác

Nếu cùng statement line key nhưng amount, currency hoặc beneficiary khác với bản đã lưu, không ghi đè. Chuyển trạng thái conflict/exception, kiểm tra file nguồn và liên hệ ngân hàng theo quy trình. Khác payload cùng khóa có thể là dữ liệu bị sửa, lỗi connector hoặc vi phạm tính duy nhất.

## 11. Hạch toán và trạng thái clearing

### 11.1. Phân biệt gửi lệnh và ghi nhận thanh toán

Khi tạo lệnh thanh toán, doanh nghiệp có thể ghi nhận trạng thái thanh toán đang xử lý hoặc dùng tài khoản trung gian tùy cấu hình ERP. Khi ngân hàng xác nhận ghi nợ, kế toán đối chiếu và clearing AP theo thiết kế.

Không ghi chi phí mua hàng lần thứ hai khi thanh toán hóa đơn. Chi phí/hàng tồn kho đã được ghi nhận theo hóa đơn/nhận hàng; thanh toán chỉ giảm tiền và giảm khoản phải trả.

### 11.2. Bút toán minh họa

Với BK-81 thanh toán IV-81 và IV-82 tổng 10.000.000 đồng:

~~~text
Nợ  Phải trả NCC-08       10.000.000
    Có  Tiền gửi ngân hàng          10.000.000
~~~

Chi tiết clearing:

- IV-81: 6.000.000 đồng.
- IV-82: 4.000.000 đồng.

Với BK-82 thanh toán IN-08 của VC-01:

~~~text
Nợ  Phải trả VC-01         1.000.000
    Có  Tiền gửi ngân hàng           1.000.000
~~~

Đây là bút toán minh họa theo mô hình đơn giản, không phải cấu hình tài khoản bắt buộc của mọi ERP. Một số hệ thống dùng payment clearing account hoặc bút toán trung gian khi phát lệnh và clearing khi sao kê xác nhận. Dự án phải thống nhất quy trình để không ghi giảm AP hai lần.

### 11.3. Số dư sau PAY-08

Sau khi hai dòng ghi nợ được đối chiếu:

- IV-81: đã thanh toán 6.000.000, còn mở 0.
- IV-82: đã thanh toán 4.000.000, còn mở 0.
- IN-08: đã thanh toán 1.000.000, còn mở 0.
- Tổng AP được thanh toán trong lô: 11.000.000 đồng.
- Tổng ghi nợ sao kê duy nhất: 11.000.000 đồng.

Khoản phải trả VC-02 trị giá 1.100.000 đồng là nghĩa vụ riêng, chưa thanh toán trong PAY-08 và vẫn còn mở. Không đưa khoản này vào phép đối chiếu BK-81 hoặc BK-82.

## 12. Xử lý ngoại lệ đối chiếu

| Ngoại lệ | Dấu hiệu | Cách xử lý |
|---|---|---|
| Không tìm thấy lệnh | Có debit trên sao kê nhưng không có payment instruction. | Giữ unmatched; xác minh nguồn và người thụ hưởng, không tự clearing. |
| Lệnh chưa có sao kê | Payment instruction đã gửi nhưng chưa có debit. | Pending/Unknown; tra cứu ngân hàng và chờ statement. |
| Sai số tiền | Debit khác tổng allocation. | Kiểm tra partial payment, phí, khấu trừ hoặc lỗi; không ép khớp. |
| Sai người thụ hưởng | Beneficiary/reference không khớp supplier. | Chặn tự động, xác minh độc lập và ghi exception. |
| Sai tiền tệ | Statement currency khác invoice/payment currency. | Kiểm tra lệnh, tỷ giá, phí và tài khoản ngoại tệ. |
| Debit trùng | Cùng reference hoặc cùng statement line xuất hiện nhiều lần. | Kiểm tra duplicate key, không ghi nhận lần hai. |
| Partial debit | Ngân hàng chỉ ghi nợ một phần. | Clearing một phần nếu được phép; giữ số dư còn mở. |
| Reversal/refund | Có dòng ghi có hoàn tiền sau debit. | Liên kết giao dịch đảo với debit gốc, mở lại AP theo quy tắc. |
| Ngày khác nhau | Booking date và value date khác ngày lệnh. | Dùng đúng loại ngày theo đối soát và kỳ kế toán. |

### 12.1. Unmatched không đồng nghĩa sai

Một dòng sao kê chưa khớp có thể do ngân hàng gửi trước phản hồi, thiếu reference hoặc giao dịch được thực hiện ngoài quy trình chuẩn. Giữ dòng ở trạng thái unmatched/pending review và giao cho Treasury/AP điều tra. Không tự tạo nhà cung cấp hoặc hạch toán vào chi phí tạm để làm sạch danh sách.

### 12.2. Partial payment

Nếu ngân hàng chỉ ghi nợ một phần của lệnh, cần biết phần nào được thanh toán và phần nào còn chờ. Không tự chia theo tỷ lệ giữa các hóa đơn nếu lệnh không chỉ định. Lưu số tiền đã thanh toán, số còn mở, phí nếu có và kết quả ngân hàng.

### 12.3. Reversal

Nếu ngân hàng hoàn lại khoản đã ghi nợ, phải liên kết dòng credit/reversal với debit gốc và payment reference. Việc mở lại AP phụ thuộc trạng thái thực tế và quy tắc kế toán; không xóa lịch sử clearing trước đó.

## 13. Quy trình đối chiếu đầu cuối

### Bước 1 – Chốt phạm vi và snapshot

Chốt pháp nhân, tài khoản ngân hàng, tiền tệ, ngày đối chiếu, trạng thái khoản mở và danh sách lệnh thanh toán đã duyệt.

### Bước 2 – Xác minh nhà cung cấp và open items

Kiểm tra mã supplier, beneficiary, invoice, số còn mở, payment block và lệnh đang xử lý. Không đưa khoản bị khóa hoặc chưa rõ trạng thái vào lệnh mới.

### Bước 3 – Import sao kê

Kiểm tra file, statement ID, account, currency, period, checksum và số dòng. Chống import lặp và giữ bản gốc để truy vết.

### Bước 4 – Match theo reference và quan hệ

Ghép statement line với payment instruction, sau đó với supplier và các invoice allocation. Kiểm tra amount, currency, beneficiary, debit indicator, ngày và trạng thái.

### Bước 5 – Xử lý ngoại lệ

Phân loại matched, unmatched, pending, rejected, duplicate hoặc conflict. Giao owner, hạn xử lý và bằng chứng.

### Bước 6 – Clearing và hạch toán

Chỉ clearing khi có bằng chứng đủ. Cập nhật payment, AP open item, bank ledger và trạng thái đối chiếu một lần.

### Bước 7 – Đối soát tổng

Đối chiếu tổng debit trên sao kê với payment instructions đã thực hiện, tổng allocation với AP cleared và số dư tài khoản ngân hàng. Tách phí, reversal và giao dịch ngoài phạm vi.

### Bước 8 – Sign-off và lưu hồ sơ

AP xác nhận hóa đơn đã clearing; Treasury xác nhận dòng ngân hàng; người có thẩm quyền xác nhận ngoại lệ và người kiểm tra độc lập hoàn tất đối soát.

~~~mermaid
flowchart TD
    A["Snapshot AP open items và payment đã duyệt"] --> B["Import sao kê và kiểm tra trùng"]
    B --> C["Chọn dòng debit"]
    C --> D["Match bank reference với payment instruction"]
    D --> E{"Lệnh và người thụ hưởng hợp lệ?"}
    E -->|Không| X["Unmatched / Exception review"]
    E -->|Có| F["Match allocation với supplier invoices"]
    F --> G{"Tổng phân bổ và số tiền khớp?"}
    G -->|Không| X
    G -->|Có| H{"Statement line đã xử lý?"}
    H -->|Có| I["Trả kết quả cũ, không clearing lại"]
    H -->|Không| J["Clearing AP và đối chiếu bank"]
    J --> K["Lưu bằng chứng và sign-off"]
~~~

## 14. Kiểm thử PAY-08

### 14.1. Bộ test

| Test ID | Kịch bản | Kết quả mong đợi |
|---|---|---|
| PAY-08-01 | ACK-08 nhận tệp có P1 và P2. | Hai lệnh vẫn chờ kết quả; chưa clearing AP. |
| PAY-08-02 | P1 mất phản hồi sau gửi. | Trạng thái Unknown; không gửi lệnh mới. |
| PAY-08-03 | BK-81 ghi nợ 10.000.000 cho P1. | Ghép một dòng sao kê với IV-81 6.000.000 và IV-82 4.000.000. |
| PAY-08-04 | P2 bị từ chối do sai mã người thụ hưởng. | IN-08 còn mở; lưu reject reason; không ghi nợ. |
| PAY-08-05 | Sửa mã VC-01 và duyệt PAY-08R/P2R. | Chỉ có P2R tham chiếu P2; không tạo hóa đơn mới. |
| PAY-08-06 | BK-82 ghi nợ 1.000.000 cho P2R. | Clearing IN-08 đúng một lần. |
| PAY-08-07 | Thông báo BK-82 được gửi lại. | Nhận diện cùng statement line; không tạo bank debit/clearing thứ hai. |
| PAY-08-08 | Một debit 10.000.000 không có P1 reference. | Unmatched; không tự ghép chỉ theo số tiền. |
| PAY-08-09 | Debit nhỏ hơn tổng allocation. | Exception/partial payment; giữ phần AP còn mở. |
| PAY-08-10 | Cùng statement line key nhưng amount khác. | Conflict; không ghi đè tự động. |
| PAY-08-11 | Nhà cung cấp có hồ sơ thay đổi tài khoản chưa xác minh. | Payment block; yêu cầu xác minh độc lập. |
| PAY-08-12 | Lệnh P1 được retry sau khi BK-81 đã ghi nợ. | Tra cứu P1/BK-81; không gửi lần hai. |

### 14.2. Bằng chứng cần lưu

- Snapshot AP open items trước thanh toán.
- Payment batch PAY-08, danh sách P1/P2 và tổng 11.000.000.
- Bằng chứng NV-DUYET phê duyệt trước khi gửi.
- ACK-08 và log truyền tải.
- Phản hồi mất kết nối/trạng thái Unknown của P1.
- Sao kê BK-81 và allocation IV-81/IV-82.
- Reject reason của P2 và bằng chứng xác minh beneficiary VC-01.
- PAY-08R, P2R và quan hệ tham chiếu P2.
- Sao kê BK-82 và log thông báo gửi lặp.
- Báo cáo AP clearing, bank reconciliation và sign-off.

Không ghi thông tin tài khoản thật hoặc dữ liệu xác thực vào log/bài thực hành. Dùng mã giả lập và kho lưu bằng chứng được phân quyền.

## 15. Vai trò và phân nhiệm

| Vai trò | Trách nhiệm |
|---|---|
| NV-LAP/AP preparer | Chọn khoản mở, lập payment proposal và cung cấp invoice allocation. |
| NV-DUYET/Approver | Kiểm tra tổng, nhà cung cấp, người thụ hưởng, khoản mở và phê duyệt. |
| Treasury | Theo dõi ngân hàng, import sao kê và xác nhận debit/credit. |
| AP accountant | Đối chiếu invoice, clearing khoản phải trả và xử lý số dư còn mở. |
| Vendor master/data steward | Xác minh hồ sơ nhà cung cấp và thay đổi thông tin thụ hưởng. |
| Integration/platform owner | Vận hành payment file, ACK, response, retry và statement feed. |
| Reconciliation reviewer | Kiểm tra độc lập mapping, số tiền, duplicate và bằng chứng. |

Người đề nghị thay đổi tài khoản không tự xác minh hoặc phê duyệt thay đổi đó. Người lập lệnh không tự phê duyệt nếu chính sách yêu cầu phân nhiệm. Người import sao kê không tự bỏ qua exception và ký đối soát cuối nếu thiếu kiểm tra độc lập.

## 16. Chỉ số theo dõi

| Chỉ số | Cách đo | Ý nghĩa |
|---|---|---|
| Tỷ lệ auto-match | Dòng sao kê được match tự động / tổng dòng ghi nợ thuộc phạm vi. | Đánh giá chất lượng reference và dữ liệu master. |
| Tỷ lệ unmatched | Dòng chưa ghép / tổng dòng cần đối chiếu. | Theo dõi giao dịch cần điều tra. |
| Duplicate notification rate | Số thông báo lặp / tổng thông báo nhận. | Theo dõi chất lượng feed và chống trùng. |
| Payment rejection rate | Lệnh bị từ chối / tổng lệnh gửi. | Phát hiện lỗi beneficiary, dữ liệu và kiểm soát. |
| Time to reconcile | Thời gian từ nhận sao kê đến sign-off. | Đo hiệu quả đối soát. |
| Open item aging after payment | Khoản vẫn mở sau khi ngân hàng đã ghi nợ. | Phát hiện lỗi clearing hoặc mapping. |
| Unexplained bank variance | Chênh lệch chưa giải thích giữa bank, payment và AP. | Chỉ số kiểm soát trọng yếu. |

Không tối ưu tỷ lệ auto-match bằng cách hạ điều kiện xác minh. Một giao dịch không đủ bằng chứng nên ở trạng thái chờ review dù làm giảm tỷ lệ tự động.

## 17. Bài tập thực hành

Ngày 18/06/2026, NV-LAP lập lô PAY-08 gồm:

- P1 cho NCC-08: IV-81 là 6.000.000 đồng và IV-82 là 4.000.000 đồng, tổng P1 là 10.000.000 đồng.
- P2 cho VC-01: IN-08 là 1.000.000 đồng.
- Tổng lô 11.000.000 đồng; NV-DUYET kiểm tra và phê duyệt trước khi gửi.

Diễn biến:

- 09:00 ACK-08 xác nhận đã nhận tệp, cả hai dòng còn chờ kết quả.
- 09:03 mất phản hồi P1; P2 bị trả do sai mã người thụ hưởng.
- 09:10 sao kê BK-81 ghi nợ 10.000.000 cho P1.
- 10:00 sửa mã VC-01, duyệt PAY-08R chỉ có P2R tham chiếu P2.
- 10:15 sao kê BK-82 ghi nợ 1.000.000 cho P2R; thông báo BK-82 được gửi lại.

**Yêu cầu:**

1. Giải thích vì sao ACK-08 chưa đủ để clearing IV-81, IV-82 và IN-08.
2. Đối chiếu BK-81 với P1 và hai hóa đơn của NCC-08.
3. Nêu cách xử lý P1 khi mất phản hồi nhưng sao kê đã ghi nợ.
4. Nêu cách xử lý P2 bị từ chối và kiểm soát PAY-08R/P2R.
5. Giải thích cách chống xử lý lặp thông báo BK-82.
6. Tính tổng ghi nợ duy nhất và xác định khoản AP còn mở ngoài lô.
7. Liệt kê bằng chứng cần có trước khi đóng đối soát.

### 17.1. Hướng tự đối chiếu

| Nội dung | Kết quả |
|---|---|
| ACK-08 | Chỉ xác nhận tệp tới; P1/P2 chưa có kết quả cuối. |
| P1/BK-81 | Một debit 10.000.000, phân bổ IV-81 6.000.000 và IV-82 4.000.000 cho NCC-08. |
| P1 mất phản hồi | Giữ Unknown, tra cứu theo mã gốc; khi có BK-81 thì liên kết, không gửi lại. |
| P2 | Rejected do sai mã người thụ hưởng; IN-08 vẫn mở. |
| PAY-08R/P2R | Sau xác minh VC-01, duyệt lệnh mới chỉ chứa P2R tham chiếu P2. |
| BK-82 | Một debit 1.000.000 cho P2R; thông báo lặp không tạo giao dịch hoặc clearing thứ hai. |
| Tổng debit duy nhất | BK-81 10.000.000 + BK-82 1.000.000 = **11.000.000 đồng**. |
| AP ngoài lô | VC-02 còn khoản mở 1.100.000 đồng; không thuộc P1/P2. |

## 18. Checklist đối chiếu sao kê với khoản mở nhà cung cấp

### Trước khi thanh toán

- [ ] Supplier và beneficiary đã xác minh, đúng pháp nhân.
- [ ] Thay đổi tài khoản có xác minh độc lập và phê duyệt đúng thẩm quyền.
- [ ] Open item đúng hóa đơn, số tiền còn mở, currency và due date.
- [ ] Không có payment block, tranh chấp hoặc lệnh đang xử lý chưa rõ kết quả.
- [ ] Allocation từng invoice được xác định và tổng khớp lệnh.
- [ ] Payment batch được người có thẩm quyền duyệt.

### Khi nhận ACK và phản hồi ngân hàng

- [ ] ACK được hiểu đúng là nhận tệp/yêu cầu theo contract.
- [ ] Kết quả P1/P2 được theo dõi riêng.
- [ ] Mất phản hồi chuyển Unknown và được tra cứu trước retry.
- [ ] Từ chối có reason code, giữ AP open item và lịch sử.
- [ ] Lệnh gửi lại có ID mới và liên kết lệnh bị từ chối.

### Khi import sao kê

- [ ] Statement ID/line ID, tài khoản, currency và kỳ được xác minh.
- [ ] Chỉ chọn đúng dòng debit thuộc phạm vi.
- [ ] Match theo payment reference, beneficiary và allocation.
- [ ] Một debit có thể phân bổ nhiều invoice nhưng phải lưu chi tiết.
- [ ] Thông báo/file sao kê lặp không tạo giao dịch hoặc clearing mới.
- [ ] Cùng khóa nhưng payload khác được đưa vào exception.

### Trước khi ký đối soát

- [ ] Tổng debit khớp payment đã thực hiện và allocation.
- [ ] AP open items được clearing đúng một lần, đúng supplier/invoice.
- [ ] Khoản bị từ chối hoặc chưa rõ kết quả vẫn ở trạng thái phù hợp.
- [ ] Phí, partial payment, reversal và unmatched được xử lý riêng.
- [ ] Bank ledger khớp sao kê và số dư tài khoản.
- [ ] AP, Treasury và reviewer lưu bằng chứng và ký đúng phạm vi.

**Đầu ra cần đạt:** bảng đối chiếu từ từng dòng sao kê ghi nợ tới payment instruction, nhà cung cấp và hóa đơn được phân bổ; trạng thái ACK/rejected/unknown/executed rõ ràng; các thông báo lặp không tạo ghi nhận lần hai; và báo cáo cuối chứng minh tổng ghi nợ, clearing AP và số dư ngân hàng nhất quán.
