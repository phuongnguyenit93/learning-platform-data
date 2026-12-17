# Dựng tệp chi mẫu có mã lô, mã từng lệnh, tiền tệ và tổng tiền kiểm soát

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Thiết kế cấu trúc tệp chi với mã lô, mã từng lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu chứng từ gốc.
2. Phân biệt một lô thanh toán với các lệnh chi và các dòng phân bổ hóa đơn bên trong lệnh.
3. Tính và kiểm tra tổng tiền, số lệnh, số hóa đơn và tổng theo từng loại tiền trước khi phê duyệt/gửi ngân hàng.
4. Tổ chức phân tách người lập, người kiểm tra, người phê duyệt và người xác minh thông tin người thụ hưởng.
5. Phân biệt ACK nhận tệp, trạng thái từng lệnh, giao dịch ghi nợ trên sao kê và trạng thái đối soát cuối cùng.
6. Xử lý lệnh mất phản hồi, bị từ chối, gửi lại, sửa thông tin thụ hưởng và thông báo sao kê lặp mà không chi tiền hai lần.
7. Lưu bằng chứng đủ để truy vết từ lô chi đến lệnh, hóa đơn, chứng từ nguồn và dòng sao kê.

Bài thuộc chương **Mô phỏng giao dịch ngân hàng** của module **ERP_IMPLEMENTATION**. Trong triển khai ERP, quy trình mua hàng, công nợ phải trả, thanh toán, phân quyền, tích hợp ngân hàng và đối soát cần được kiểm thử cùng nhau. Một tệp chi không chỉ là danh sách số tiền cần chuyển. Tệp phải cho biết lệnh nào thuộc lô nào, trả cho ai, thanh toán hóa đơn nào, dùng tiền tệ gì và tham chiếu chứng từ nguồn nào. Người lập và người duyệt phải kiểm soát tổng tiền trước khi gửi; sau khi gửi, hệ thống phải theo dõi kết quả từng lệnh. ACK xác nhận ngân hàng hoặc cổng kết nối đã nhận tệp không có nghĩa mọi lệnh đã được ghi nợ. Khi mất phản hồi, phải tra cứu trạng thái và đối chiếu sao kê trước khi gửi lại.

## 1. Phân biệt lô chi, lệnh chi và phân bổ hóa đơn

### 1.1. Ba cấp dữ liệu

| Cấp | Vai trò | Ví dụ trong bài |
|---|---|---|
| **Lô thanh toán (payment batch)** | Gom các lệnh được lập, kiểm tra và gửi trong cùng một lần | PAY-08 |
| **Lệnh thanh toán (payment instruction)** | Một chỉ thị chuyển tiền cho một người thụ hưởng với số tiền và tiền tệ xác định | P1, P2 |
| **Phân bổ hóa đơn (invoice allocation/remittance detail)** | Giải thích lệnh thanh toán đang tất toán hóa đơn hoặc khoản phải trả nào | P1 phân bổ cho IV-81 và IV-82 |

Một lệnh có thể thanh toán nhiều hóa đơn của cùng một người thụ hưởng. Vì vậy, số lệnh không nhất thiết bằng số hóa đơn. Trong ví dụ, P1 là một lệnh 10.000.000 đồng cho NCC-08, được phân bổ cho hai hóa đơn IV-81 và IV-82. P2 là một lệnh 1.000.000 đồng cho VC-01, thanh toán hóa đơn IN-08.

### 1.2. Vì sao cần tách ba cấp?

- Mã lô giúp kiểm soát tổng tiền, số lệnh, ngày lập, người lập và lần gửi.
- Mã lệnh giúp theo dõi kết quả ngân hàng riêng cho từng khoản chi.
- Dòng phân bổ giúp kế toán biết hóa đơn nào đã được thanh toán, còn mở bao nhiêu và tránh tất toán nhầm.

Nếu chỉ lưu một dòng tổng 11.000.000 đồng, hệ thống không biết 10.000.000 đồng thuộc hai hóa đơn NCC-08 và 1.000.000 đồng thuộc hóa đơn VC-01. Nếu coi mỗi hóa đơn là một lệnh độc lập, có thể tạo ba lệnh ngân hàng trong khi quy trình mẫu yêu cầu P1 gộp hai hóa đơn thành một lệnh.

### 1.3. Mã lô và mã lệnh phải ổn định

- Mã lô định danh một lần lập/gửi cụ thể; ví dụ PAY-08.
- Mã lệnh định danh một chỉ thị chi bên trong lô; ví dụ P1 và P2.
- Khi lệnh bị từ chối và cần lập lại theo quy trình, tạo mã lô/lệnh mới có liên kết với lệnh cũ; ví dụ PAY-08R và P2R tham chiếu P2.
- Không tái sử dụng mã lệnh đã bị từ chối cho một khoản chi khác.
- Khi nhận lại cùng một thông báo ngân hàng, dùng mã giao dịch/sao kê của ngân hàng để nhận diện thông báo lặp, không tạo một khoản chi mới.

## 2. Cấu trúc dữ liệu của tệp chi

### 2.1. Phần đầu lô (batch header)

Phần đầu lô nên có tối thiểu:

| Trường | Ý nghĩa | Ví dụ |
|---|---|---|
| Mã lô | Định danh lô | PAY-08 |
| Ngày giờ lập | Thời điểm tạo tệp và múi giờ | 18/06/2026, giờ Việt Nam |
| Đơn vị trả tiền | Pháp nhân hoặc tổ chức gửi tiền | TM01 |
| Tiền tệ lô | Tiền tệ dùng cho các lệnh trong lô | VND |
| Số lệnh | Số payment instruction duy nhất | 2 |
| Số dòng phân bổ | Số dòng invoice allocation | 3 |
| Tổng tiền kiểm soát | Tổng số tiền của các lệnh trong cùng tiền tệ | 11.000.000 VND |
| Người lập | Người tạo lô | NV-LAP |
| Người duyệt | Người kiểm tra/phê duyệt | NV-DUYET |
| Phiên bản/loại tệp | Nhận diện định dạng và phiên bản | Theo hợp đồng giao diện ngân hàng |
| Trạng thái | Trạng thái xử lý của lô | Draft, Validated, Approved, Sent, Reconciled |

Tệp thực tế có thể cần thêm thông tin ngân hàng, tài khoản nguồn, chữ ký số, checksum, mã chi nhánh hoặc mã dịch vụ. Những trường đó phải theo đúng đặc tả của ngân hàng và được bảo vệ. Trong dữ liệu thực hành này chỉ dùng mã người thụ hưởng thử; không đưa số tài khoản thật vào tệp hoặc ví dụ.

### 2.2. Phần lệnh thanh toán

Mỗi lệnh nên có:

| Trường | Ý nghĩa |
|---|---|
| Mã lô | Lô chứa lệnh |
| Mã lệnh | Khóa duy nhất trong phạm vi lô hoặc theo quy tắc toàn hệ thống |
| Mã người thụ hưởng | Mã nhà cung cấp/đối tác đã được xác minh |
| Tên người thụ hưởng | Tên chuẩn lấy từ hồ sơ đã duyệt |
| Mã hóa đơn/tham chiếu | Hóa đơn hoặc khoản phải trả được thanh toán |
| Số tiền | Số tiền của lệnh |
| Tiền tệ | Mã tiền tệ |
| Tham chiếu gốc | PO, hóa đơn, chứng từ công nợ hoặc tham chiếu nghiệp vụ đã duyệt |
| Nội dung chuyển tiền | Nội dung theo quy ước của ngân hàng/nhà cung cấp |
| Trạng thái lệnh | Pending, Accepted, Rejected, Unknown, Paid, Reconciled |

Một số ngân hàng giới hạn độ dài nội dung chuyển tiền hoặc cách truyền nhiều hóa đơn. Do đó, cần tách mô hình dữ liệu nội bộ khỏi định dạng tệp upload cụ thể; adapter chuyển đổi sang schema ngân hàng theo phiên bản đã kiểm thử.

### 2.3. Phần phân bổ hóa đơn

Mỗi dòng phân bổ nên ghi:

- Mã lệnh.
- Mã hóa đơn.
- Mã chứng từ công nợ phải trả hoặc tham chiếu nguồn.
- Số tiền phân bổ.
- Tiền tệ.
- Số tiền hóa đơn còn mở trước thanh toán.
- Số tiền còn mở sau phân bổ.

Tổng phân bổ của một lệnh phải bằng số tiền lệnh, trừ khi hợp đồng thanh toán cho phép phí/khấu trừ riêng và các khoản đó được biểu diễn bằng trường độc lập. Không tự giảm số tiền hóa đơn bằng cách ghi phí ngân hàng vào cùng một trường.

## 3. Tệp chi mẫu PAY-08

### 3.1. Dữ kiện mô phỏng

Ca thực hành dùng công ty TM01, ngày **18/06/2026**, giờ Việt Nam, tiền tệ VND. NV-LAP lập lô và NV-DUYET kiểm tra tổng **11.000.000 đồng**, sau đó phê duyệt trước khi gửi.

| Lệnh | Người thụ hưởng | Hóa đơn | Số tiền | Tiền tệ | Tham chiếu gốc |
|---|---|---|---:|---|---|
| P1 | NCC-08 | IV-81 | 6.000.000 | VND | PO-08 / GR-81 |
| P1 | NCC-08 | IV-82 | 4.000.000 | VND | PO-08 / GR-82 |
| P2 | VC-01 | IN-08 | 1.000.000 | VND | IN-08 |

Hai dòng IV-81 và IV-82 là hai phân bổ thuộc cùng lệnh P1. Khi xuất thành lệnh chuyển tiền, P1 có tổng 10.000.000 đồng; không được gửi thành hai lần chuyển 6.000.000 và 4.000.000 nếu đặc tả lệnh yêu cầu một giao dịch cho P1.

### 3.2. Phần đầu lô mẫu

| Trường | Giá trị |
|---|---:|
| Mã lô | PAY-08 |
| Ngày lập | 18/06/2026 |
| Đơn vị trả tiền | TM01 |
| Tiền tệ | VND |
| Số lệnh | 2 |
| Số dòng phân bổ | 3 |
| Tổng tiền kiểm soát | **11.000.000 VND** |
| Người lập | NV-LAP |
| Người duyệt | NV-DUYET |

### 3.3. Bảng lệnh thanh toán mẫu

| Mã lô | Mã lệnh | Người thụ hưởng | Hóa đơn/tham chiếu | Số tiền lệnh | Tiền tệ | Tham chiếu gốc |
|---|---|---|---|---:|---|---|
| PAY-08 | P1 | NCC-08 | IV-81, IV-82 | 10.000.000 | VND | PO-08 |
| PAY-08 | P2 | VC-01 | IN-08 | 1.000.000 | VND | IN-08 |

### 3.4. Bảng phân bổ chi tiết

| Mã lệnh | Hóa đơn | Số tiền phân bổ | Tiền tệ |
|---|---|---:|---|
| P1 | IV-81 | 6.000.000 | VND |
| P1 | IV-82 | 4.000.000 | VND |
| P2 | IN-08 | 1.000.000 | VND |

Kiểm tra:

- P1: 6.000.000 + 4.000.000 = **10.000.000 VND**.
- P2: **1.000.000 VND**.
- Tổng lô: 10.000.000 + 1.000.000 = **11.000.000 VND**.
- Số lệnh: **2**; số dòng phân bổ: **3**.

### 3.5. Ví dụ biểu diễn CSV logic

Đây là biểu diễn trao đổi nội bộ để minh họa các trường và tổng kiểm soát. Không coi đây là định dạng upload chuẩn của một ngân hàng cụ thể:

| batch_id | instruction_id | beneficiary_code | invoice_refs | amount | currency | source_reference |
|---|---|---|---|---:|---|---|
| PAY-08 | P1 | NCC-08 | IV-81; IV-82 | 10000000 | VND | PO-08 |
| PAY-08 | P2 | VC-01 | IN-08 | 1000000 | VND | IN-08 |

Nếu ngân hàng yêu cầu một dòng cho mỗi hóa đơn, hệ thống phải chuyển đổi qua adapter nhưng vẫn giữ quan hệ để bảo đảm tổng của các dòng ngân hàng thuộc P1 bằng 10.000.000 đồng. Không nhân đôi lệnh P1 chỉ vì có hai hóa đơn tham chiếu.

## 4. Kiểm soát tổng tiền và tiền tệ

### 4.1. Các phép kiểm tra bắt buộc

Trước khi phê duyệt, hệ thống cần kiểm tra:

1. Tổng tiền các lệnh bằng tổng tiền kiểm soát ở phần đầu lô.
2. Số lệnh duy nhất bằng số lệnh khai báo.
3. Số dòng phân bổ bằng số dòng khai báo.
4. Tổng phân bổ theo từng lệnh bằng số tiền lệnh.
5. Tổng phân bổ theo hóa đơn không vượt số dư còn mở, trừ ngoại lệ được duyệt.
6. Mã người thụ hưởng khớp hồ sơ đã xác minh.
7. Tiền tệ của hóa đơn, lệnh và lô tương thích theo chính sách.
8. Không có lệnh trùng hoặc hóa đơn bị thanh toán hai lần.
9. Tổng theo tiền tệ được tính riêng; không cộng trực tiếp VND với USD hoặc loại tiền khác.
10. Số tiền, dấu thập phân, làm tròn và đơn vị nhỏ nhất tuân theo schema ngân hàng.

### 4.2. Kiểm soát theo từng tiền tệ

Ca PAY-08 chỉ có VND nên tổng lô là 11.000.000 VND. Nếu một lô có nhiều tiền tệ, phải:

- Tách tổng kiểm soát theo từng currency.
- Ghi rõ currency trên từng lệnh và dòng phân bổ.
- Không cộng các số tiền khác tiền tệ thành một tổng duy nhất.
- Nếu ngân hàng yêu cầu quy đổi, lưu riêng số tiền gốc, tỷ giá, ngày tỷ giá, tiền tệ thanh toán và số tiền quy đổi.
- Đối chiếu theo tiền tệ thực tế ghi nợ trên sao kê.

Ví dụ, 10.000.000 VND và 1.000 USD không thể cộng thành “10.001.000”. Phải có hai tổng riêng hoặc quy đổi theo tỷ giá được phê duyệt với mục đích báo cáo; tổng kiểm soát thanh toán vẫn giữ theo từng tiền tệ ngân hàng thực chuyển.

### 4.3. Số lệnh khác số hóa đơn

Trong PAY-08:

- 2 lệnh thanh toán.
- 3 dòng phân bổ hóa đơn.
- 3 hóa đơn được tham chiếu.

Một lệnh P1 trả hai hóa đơn. Nếu chỉ đếm số hóa đơn để so với số lệnh, hệ thống sẽ báo sai. Ngược lại, nếu gom tất cả hóa đơn của một nhà cung cấp vào một lệnh mà không giữ chi tiết phân bổ, công nợ theo hóa đơn không thể được tất toán chính xác.

### 4.4. Kiểm soát trailer và checksum

Định dạng ngân hàng có thể hỗ trợ trailer hoặc control record chứa số dòng, số lệnh và tổng tiền. Khi đó:

- Header và trailer phải dùng cùng mã lô và tiền tệ.
- Số dòng/lệnh ở trailer phải khớp phần chi tiết.
- Tổng tiền trailer phải bằng tổng các lệnh theo tiền tệ.
- Nếu dùng checksum/hash hoặc chữ ký số, tính trên đúng byte của tệp theo đặc tả.
- Không sửa nội dung tệp sau khi đã ký/phê duyệt; nếu cần sửa, tạo phiên bản/lô mới.

Checksum chứng minh tệp không thay đổi sau khi tạo theo cơ chế đã chọn; nó không chứng minh người thụ hưởng hoặc hóa đơn là đúng. Kiểm tra nghiệp vụ vẫn phải được thực hiện riêng.

## 5. Phân quyền và xác minh người thụ hưởng

### 5.1. Phân tách nhiệm vụ

| Vai trò | Trách nhiệm |
|---|---|
| **Người yêu cầu** | Đề nghị thanh toán và cung cấp chứng từ |
| **Người lập lô (maker)** | Chọn hóa đơn/khoản phải trả, tạo lệnh và lập tệp |
| **Người xác minh** | Xác minh hồ sơ người thụ hưởng, mã đăng ký và thay đổi thông tin qua đầu mối đã đăng ký |
| **Người duyệt (checker/approver)** | Kiểm tra tổng tiền, người thụ hưởng, hóa đơn, tiền tệ và phê duyệt |
| **Người gửi** | Gửi tệp đã duyệt qua kênh được phép |
| **Kế toán công nợ** | Theo dõi hóa đơn còn mở và ghi nhận thanh toán |
| **Kiểm soát viên** | Xác nhận ngoại lệ/khóa thanh toán theo thẩm quyền |

Một người không được tự yêu cầu thay đổi tài khoản, tự xác minh, tự gỡ khóa và tự duyệt khoản thanh toán đó. Quyền lập lô không mặc nhiên bao gồm quyền phê duyệt hoặc giải phóng khóa.

### 5.2. Kiểm tra hồ sơ người thụ hưởng

Trước khi lập lệnh:

- Mã người thụ hưởng phải liên kết với hồ sơ nhà cung cấp/đối tác đã được phê duyệt.
- Tên và thông tin nhận tiền phải khớp nguồn chuẩn.
- Thay đổi tài khoản phải được xác minh qua đầu mối đã đăng ký, không dựa trên email hoặc cuộc gọi mới do người đề nghị cung cấp.
- Lưu người yêu cầu, người xác minh, người duyệt, thời điểm và kết quả.
- Khóa thanh toán phải được gỡ bởi người có thẩm quyền độc lập.

### 5.3. Áp dụng vào hồ sơ NCC-08/NCC-88

Trong ca TM-08:

- NCC-08 có mã đăng ký mẫu DK08, tài khoản thử TK08 và quyền bán HH-08 cho M01 đến hết 30/06.
- Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác; phải chuyển xác minh trước khi cấp mã.
- Tách người yêu cầu, người xác minh và trưởng mua phê duyệt.
- Đề nghị đổi tài khoản làm phát sinh HOLD-08; khóa thanh toán được kế toán áp dụng độc lập.
- Kiểm soát viên xác minh qua đầu mối đã đăng ký ngày 16/06; hồ sơ đổi ngân hàng bị bác, tiếp tục dùng tài khoản cũ đã xác minh.
- Người đề nghị không được tự gỡ khóa.

Đến ngày 18/06, P1 chỉ được lập với hồ sơ người thụ hưởng đã xác minh và trạng thái thanh toán đã được giải phóng đúng thẩm quyền. Ví dụ không chứa số tài khoản thật; TK08 chỉ là mã tài khoản thử.

## 6. Vòng đời lô và trạng thái từng lệnh

### 6.1. Trạng thái lô

Một vòng đời tham khảo:

1. **Draft:** lô đang được lập.
2. **Validated:** dữ liệu, phân bổ và tổng tiền đã qua kiểm tra.
3. **Approved:** người có thẩm quyền đã phê duyệt.
4. **Sent:** tệp đã được gửi qua kênh kết nối.
5. **Acknowledged:** cổng/ngân hàng xác nhận đã nhận tệp.
6. **Partially processed:** các lệnh có kết quả khác nhau.
7. **Reconciled:** các lệnh đã được đối chiếu với kết quả ngân hàng/sao kê.
8. **Closed:** lô được đóng sau khi mọi ngoại lệ được xử lý.

Lô có thể được ACK nhưng một số lệnh vẫn bị từ chối hoặc chưa rõ kết quả. Không dùng một trạng thái lô duy nhất để ghi đè trạng thái từng lệnh.

### 6.2. Trạng thái lệnh

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| Pending | Đã lập/đã gửi nhưng chưa có kết quả cuối | Chờ phản hồi hoặc truy vấn |
| Accepted/Received | Ngân hàng nhận lệnh để xử lý | Chưa kết luận đã ghi nợ |
| Rejected | Lệnh bị từ chối | Giữ mã lỗi, xử lý nguyên nhân và tạo lệnh/lô mới nếu được duyệt |
| Unknown | Mất phản hồi, chưa xác định đích đã xử lý hay chưa | Tra cứu theo mã lệnh/tham chiếu trước khi gửi lại |
| Paid/Executed | Ngân hàng báo thực hiện hoặc sao kê ghi nợ | Đối chiếu số tiền, người thụ hưởng và tham chiếu |
| Reconciled | Đã khớp với sao kê và phân bổ công nợ | Ghi nhận tất toán đúng hóa đơn |

### 6.3. ACK không phải bằng chứng thanh toán

ACK-08 lúc 09:00 xác nhận ngân hàng/cổng đã nhận tệp PAY-08. Ở thời điểm đó cả P1 và P2 vẫn chờ kết quả. Chỉ sau khi có kết quả lệnh và đối chiếu sao kê mới kết luận lệnh đã được thực hiện.

Với P1, phản hồi bị mất không có nghĩa ngân hàng chưa chuyển tiền. Với P2, lỗi mã người thụ hưởng là từ chối cụ thể. Hai trạng thái phải được xử lý khác nhau.

## 7. Diễn biến PAY-08 và xử lý ngoại lệ

### 7.1. Timeline

| Giờ Việt Nam ngày 18/06/2026 | Sự kiện | Trạng thái cần ghi |
|---|---|---|
| 09:00 | ACK-08 xác nhận đã nhận tệp | P1 và P2 đều còn chờ kết quả |
| 09:03 | Mất phản hồi P1; P2 bị trả vì sai mã thụ hưởng | P1 = Unknown; P2 = Rejected |
| 09:10 | Sao kê BK-81 ghi nợ 10.000.000 cho P1 | P1 được đối chiếu với IV-81 và IV-82, chỉ một lần ghi nợ |
| 10:00 | Sửa mã VC-01, duyệt lô PAY-08R chỉ có P2R tham chiếu P2 | Giữ lịch sử P2 bị từ chối; không lập thêm hóa đơn |
| 10:15 | BK-82 ghi nợ 1.000.000 cho P2R; thông báo được gửi lại | Chỉ có một dòng sao kê BK-82, tổng hai dòng ghi nợ duy nhất là 11.000.000 |

### 7.2. Xử lý P1 mất phản hồi

P1 là lệnh 10.000.000 đồng trả NCC-08 cho IV-81 và IV-82. Khi mất phản hồi lúc 09:03:

1. Đánh dấu P1 là Unknown, giữ nguyên mã lệnh và tham chiếu.
2. Không gửi lại toàn bộ PAY-08.
3. Tra cứu theo mã lệnh/tham chiếu gốc tại cổng hoặc ngân hàng.
4. Đối chiếu sao kê BK-81 lúc 09:10.
5. Xác nhận BK-81 ghi nợ đúng 10.000.000 đồng và khớp hai hóa đơn NCC-08.
6. Ghi P1 là Paid/Executed rồi Reconciled; lưu bằng chứng chỉ có một lần ghi nợ.

Nếu chưa có sao kê hoặc kết quả tra cứu, giữ Unknown và giao người phụ trách đối chiếu. Không tạo lệnh mới chỉ vì phản hồi bị mất.

### 7.3. Xử lý P2 bị từ chối

P2 là lệnh 1.000.000 đồng cho VC-01 thanh toán IN-08. Ngân hàng trả do sai mã người thụ hưởng:

1. Giữ P2 ở trạng thái Rejected cùng mã lỗi.
2. Không đánh dấu IN-08 đã thanh toán; hóa đơn vẫn còn mở.
3. Xác minh và sửa mã VC-01 theo hồ sơ đã duyệt.
4. Tạo lô mới PAY-08R chỉ có lệnh P2R, số tiền 1.000.000 VND, tham chiếu P2.
5. Duyệt lại lô mới theo quy trình maker-checker.
6. Khi BK-82 ghi nợ 1.000.000 đồng, đối chiếu với P2R và IN-08.
7. Nếu thông báo BK-82 được gửi lặp, nhận diện cùng giao dịch ngân hàng và không ghi nợ/tất toán lần thứ hai.

PAY-08R có tổng riêng 1.000.000 đồng. Không đưa P1 vào PAY-08R vì P1 đã được xác nhận qua BK-81. Không tạo hóa đơn mới để thay thế P2; chỉ xử lý lại lệnh thanh toán cho hóa đơn IN-08 đang mở.

### 7.4. Đối chiếu tổng gửi và tổng thực chi

| Chỉ tiêu | Số tiền |
|---|---:|
| Tổng lô PAY-08 đã gửi | 11.000.000 VND |
| P1 được ghi nợ theo BK-81 | 10.000.000 VND |
| P2 bị từ chối | 1.000.000 VND |
| Tổng lô PAY-08R gửi lại riêng P2R | 1.000.000 VND |
| P2R được ghi nợ theo BK-82 | 1.000.000 VND |
| **Tổng ghi nợ duy nhất trên sao kê** | **11.000.000 VND** |

Không cộng 11.000.000 của lô đầu với 1.000.000 của lô sửa để kết luận đã chi 12.000.000. P2 trong lô đầu bị từ chối nên không tạo giao dịch ghi nợ; P2R là lần thực hiện thành công thay thế cho P2.

## 8. Đối soát ngân hàng và công nợ

### 8.1. Ba bước đối soát

**Bước 1 — Đối soát lô và lệnh**

- Lô đã gửi đúng phiên bản và tổng kiểm soát.
- Mỗi lệnh có kết quả cuối hoặc trạng thái Unknown được giao xử lý.
- Lệnh bị từ chối không bị đánh dấu đã thanh toán.
- Lệnh được gửi lại có tham chiếu lệnh cũ và lý do.

**Bước 2 — Đối soát sao kê**

- Ghép dòng ghi nợ theo mã giao dịch ngân hàng, số tiền, tiền tệ, ngày và tham chiếu.
- Phát hiện một lệnh có nhiều lần ghi nợ hoặc một thông báo sao kê bị gửi lặp.
- Phân biệt thông báo lặp với giao dịch ngân hàng lặp thực sự.
- Đối chiếu tổng ghi nợ duy nhất với các lệnh Paid.

**Bước 3 — Đối soát hóa đơn/AP**

- P1 phân bổ 6.000.000 cho IV-81 và 4.000.000 cho IV-82.
- P2R phân bổ 1.000.000 cho IN-08.
- Hóa đơn chỉ được tất toán một lần.
- Số dư AP sau thanh toán khớp sổ chi tiết và GL theo cơ chế hạch toán đã cấu hình.

### 8.2. Khóa chống thanh toán trùng

Trước khi tạo hoặc gửi lệnh, kiểm tra:

- Hóa đơn còn số dư phải trả.
- Không có lệnh đang Pending/Unknown cho cùng khoản phải trả.
- Không có lệnh Paid/Reconciled đã thanh toán phần số tiền đó.
- Mã lô/lệnh và tham chiếu ngân hàng chưa được dùng cho một giao dịch khác.
- Nếu gửi lại, phải có kết quả tra cứu hoặc bằng chứng lệnh cũ bị từ chối/hủy.

Một thông báo sao kê gửi lại không phải một giao dịch mới. Dùng mã giao dịch ngân hàng và khóa đối soát để nhận diện trùng; không dựa riêng vào nội dung mô tả tự do.

### 8.3. Lưu bằng chứng

Hồ sơ mỗi lệnh cần lưu:

- Mã lô, mã lệnh và mã lệnh gốc nếu là lần gửi lại.
- Người thụ hưởng và phiên bản hồ sơ đã xác minh.
- Hóa đơn và số tiền phân bổ.
- Tiền tệ, tham chiếu gốc và tổng kiểm soát.
- Người lập, người duyệt, thời điểm phê duyệt.
- Tên/phiên bản tệp, checksum hoặc chữ ký nếu có.
- ACK, phản hồi từng lệnh, mã lỗi và lịch sử retry.
- Mã giao dịch/dòng sao kê, thời điểm ghi nợ và kết quả đối soát.

Không ghi số tài khoản thật, thông tin xác thực hoặc dữ liệu nhạy cảm không cần thiết vào nhật ký thử. Dùng mã giả lập và vùng lưu có kiểm soát quyền.

## 9. Kiểm thử và tiêu chí nghiệm thu

### 9.1. Bộ kiểm thử tối thiểu

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **BTF-01** | Lập lô PAY-08 với P1/P2 | Có 2 lệnh, 3 dòng phân bổ, tổng 11.000.000 VND |
| **BTF-02** | Tổng phân bổ P1 không bằng 10.000.000 | Chặn validation |
| **BTF-03** | Tổng header không bằng tổng lệnh | Chặn phê duyệt/gửi |
| **BTF-04** | Trộn VND và USD trong một tổng | Tách tổng theo tiền tệ hoặc từ chối theo schema |
| **BTF-05** | Một hóa đơn có số dư mở thấp hơn số phân bổ | Chặn hoặc yêu cầu phê duyệt ngoại lệ |
| **BTF-06** | Mã người thụ hưởng không khớp hồ sơ đã xác minh | Chặn lệnh |
| **BTF-07** | Người lập tự phê duyệt lô | Từ chối do vi phạm phân tách nhiệm vụ |
| **BTF-08** | ACK-08 tới nhưng chưa có kết quả lệnh | P1/P2 vẫn Pending |
| **BTF-09** | P1 mất phản hồi nhưng ngân hàng đã ghi nợ | Tra cứu BK-81; không gửi lại P1 |
| **BTF-10** | P2 bị từ chối sai mã thụ hưởng | Giữ P2 Rejected; tạo PAY-08R/P2R riêng sau xác minh |
| **BTF-11** | Thông báo BK-82 được gửi lặp | Chỉ một giao dịch sao kê và một lần tất toán |
| **BTF-12** | Gửi lại toàn bộ PAY-08 sau khi P1 đã trả tiền | Chặn hoặc cảnh báo nguy cơ trả trùng |
| **BTF-13** | Sửa tệp sau khi đã ký/phê duyệt | Hủy hiệu lực phê duyệt; yêu cầu tạo phiên bản/lô mới |
| **BTF-14** | Hóa đơn đã tất toán được đưa vào lô mới | Chặn thanh toán trùng |
| **BTF-15** | Đối soát P1 với IV-81/IV-82 | 6.000.000 + 4.000.000 = 10.000.000 |
| **BTF-16** | Đối soát toàn bộ PAY-08 và PAY-08R | Tổng ghi nợ duy nhất 11.000.000 VND |

### 9.2. Tiêu chí nghiệm thu

Tệp chi mẫu đạt khi:

- Header có mã lô, ngày giờ, đơn vị trả tiền, tiền tệ, số lệnh, số dòng và tổng kiểm soát.
- Mỗi lệnh có mã riêng, người thụ hưởng đã xác minh, hóa đơn/tham chiếu, số tiền và tiền tệ.
- Mỗi lệnh có phân bổ chi tiết; tổng phân bổ bằng số tiền lệnh.
- Tổng lệnh bằng tổng header theo từng tiền tệ.
- Maker và checker được phân tách; thay đổi người thụ hưởng có xác minh độc lập.
- ACK kỹ thuật không bị coi là bằng chứng đã ghi nợ.
- Unknown được tra cứu trước khi retry; Rejected được giữ lịch sử.
- Gửi lại một lệnh không làm gửi lại các lệnh đã thành công.
- Sao kê lặp không tạo bút toán hoặc tất toán lặp.
- Có thể truy vết từ lô đến lệnh, hóa đơn, chứng từ gốc và dòng sao kê.

### 9.3. Hồ sơ bàn giao

Nhóm triển khai cần bàn giao:

1. Đặc tả schema tệp và phiên bản adapter ngân hàng.
2. Mẫu batch header, payment instruction và invoice allocation.
3. Bảng tổng kiểm soát theo tiền tệ.
4. Ma trận quyền maker-checker và quy trình xác minh người thụ hưởng.
5. Mapping mã lệnh với hóa đơn và chứng từ nguồn.
6. Quy trình xử lý ACK, Pending, Unknown, Rejected, Paid và Reconciled.
7. Test case, log, kết quả đối soát và bằng chứng ký nhận.
8. Runbook xử lý mất phản hồi, lệnh từ chối, thông báo sao kê lặp và khôi phục.

## 10. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Chỉ có mã lô, không có mã lệnh | Không theo dõi được kết quả từng khoản chi | Mỗi lệnh có ID duy nhất |
| Một lệnh có nhiều hóa đơn nhưng không có allocation | Không biết hóa đơn nào đã được tất toán | Lưu phân bổ theo hóa đơn |
| Đếm số hóa đơn thay cho số lệnh | Sai control count | Quản lý instruction count và allocation count riêng |
| Coi ACK là đã thanh toán | Đánh dấu AP đã trả trước khi ngân hàng ghi nợ | Chờ kết quả lệnh và sao kê |
| Gửi lại toàn bộ lô khi một lệnh mất phản hồi | Trả trùng các lệnh đã thực hiện | Tra cứu và retry riêng lệnh chưa rõ |
| Coi lệnh bị từ chối là đã trả | AP bị tất toán sai | Giữ trạng thái Rejected và hóa đơn còn mở |
| Sửa mã thụ hưởng mà không xác minh | Chuyển tiền sai đối tượng | Xác minh độc lập qua đầu mối đăng ký |
| Cộng tiền khác tiền tệ | Tổng kiểm soát vô nghĩa | Tính tổng riêng theo currency |
| Dùng lại mã lệnh bị từ chối | Mất lịch sử và khó đối soát | Tạo mã mới, tham chiếu lệnh cũ |
| Ghi thông báo sao kê lặp thành hai giao dịch | Tất toán AP hai lần | Dedupe bằng bank transaction ID và khóa đối soát |

## 11. Bài tập thực hành và tự đối chiếu

### Bài 1 — Lập lô và kiểm tra tổng

Ngày 18/06/2026, NV-LAP lập PAY-08. P1 trả NCC-08 cho IV-81 là 6.000.000 đồng và IV-82 là 4.000.000 đồng. P2 trả VC-01 cho IN-08 là 1.000.000 đồng. Tất cả dùng VND. NV-DUYET phải kiểm tra trước khi gửi.

**Yêu cầu:** Xác định số lệnh, số dòng phân bổ, tổng P1, tổng P2 và tổng lô.

**Tự đối chiếu:** 2 lệnh, 3 dòng phân bổ; P1 = 10.000.000 VND; P2 = 1.000.000 VND; tổng lô = **11.000.000 VND**. Người lập NV-LAP và người duyệt NV-DUYET là hai vai trò riêng.

### Bài 2 — Xử lý mất phản hồi và từ chối

ACK-08 xác nhận tệp đã tới lúc 09:00. Lúc 09:03 mất phản hồi P1, còn P2 bị từ chối vì sai mã người thụ hưởng. BK-81 lúc 09:10 ghi nợ 10.000.000 đồng cho P1. Lúc 10:00 tạo PAY-08R chỉ gồm P2R tham chiếu P2. BK-82 lúc 10:15 ghi nợ 1.000.000 đồng; thông báo BK-82 được gửi lại.

**Yêu cầu:** Nêu trạng thái từng lệnh và tổng ghi nợ duy nhất.

**Tự đối chiếu:** ACK-08 chỉ xác nhận nhận tệp. P1 ban đầu Unknown rồi được xác nhận Paid/Reconciled qua BK-81, không gửi lại. P2 Rejected và IN-08 còn mở. P2R được lập trong PAY-08R, sau BK-82 được Paid/Reconciled. Thông báo BK-82 lặp không tạo giao dịch thứ hai. Tổng ghi nợ duy nhất là **11.000.000 VND**, không phải 12.000.000.

### Bài 3 — Thay đổi thông tin người thụ hưởng

NCC-08 có mã đăng ký DK08 và tài khoản thử TK08. Hồ sơ mới NCC-88 có cùng DK08 nhưng khai tài khoản khác. Người đề nghị muốn tự gỡ khóa để thanh toán.

**Yêu cầu:** Nêu các bước kiểm soát.

**Tự đối chiếu:** Không cấp mã mới hoặc đổi tài khoản chỉ dựa trên hồ sơ đề nghị. Tách người yêu cầu, người xác minh và trưởng mua phê duyệt; kiểm soát viên xác minh qua đầu mối đã đăng ký. Trong dữ kiện mô phỏng, hồ sơ đổi ngân hàng bị bác, tiếp tục dùng tài khoản cũ đã xác minh. Người đề nghị không được tự gỡ HOLD-08 hoặc khóa thanh toán.

### Bài 4 — Tệp nhiều tiền tệ

Một lô giả định có lệnh 10.000.000 VND và lệnh 1.000 USD. Không có tỷ giá được cung cấp.

**Yêu cầu:** Có được ghi tổng kiểm soát là 10.001.000 không?

**Tự đối chiếu:** Không. Phải có hai tổng riêng: 10.000.000 VND và 1.000 USD. Chỉ lập tổng quy đổi nếu có tỷ giá, ngày tỷ giá, mục đích và quy tắc làm tròn được phê duyệt; tổng kiểm soát ngân hàng vẫn theo tiền tệ thanh toán.

### Bài 5 — Nhận diện thông báo lặp

BK-82 ghi nợ 1.000.000 đồng cho P2R. Cùng thông báo BK-82 được gửi tới ERP hai lần.

**Yêu cầu:** Hệ thống nên làm gì để không tất toán IN-08 hai lần?

**Tự đối chiếu:** Dùng mã giao dịch ngân hàng BK-82 và khóa đối soát để nhận diện cùng một sự kiện; lần nhận sau chỉ ghi log nhận lặp, không tạo dòng sao kê/bút toán/tất toán thứ hai. Đối chiếu P2R với IN-08 đúng một lần.

## Ghi nhớ

Một tệp chi cần quản lý riêng **lô, lệnh thanh toán và phân bổ hóa đơn**. Header kiểm soát số lệnh, số dòng và tổng tiền theo từng tiền tệ; từng lệnh phải truy được người thụ hưởng, hóa đơn và chứng từ gốc. Người lập, người xác minh và người duyệt phải được phân tách. ACK chỉ xác nhận tệp đã tới; kết quả từng lệnh và sao kê mới xác nhận tiền đã được ghi nợ. Khi mất phản hồi, tra cứu trước khi gửi lại; khi bị từ chối, giữ lịch sử và lập lệnh mới có tham chiếu; khi thông báo sao kê lặp, không tất toán hai lần. **Lô chi chỉ được đóng khi tổng kiểm soát, từng lệnh, hóa đơn và sao kê đã đối chiếu đầy đủ.**
