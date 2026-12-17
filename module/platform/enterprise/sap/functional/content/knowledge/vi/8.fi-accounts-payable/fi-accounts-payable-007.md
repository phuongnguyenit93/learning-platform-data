# Thiết lập hoặc kiểm tra payment method, payment block và chương trình thanh toán

Một hóa đơn đến hạn không có nghĩa là được phép thanh toán; một payment proposal có số tiền đúng chưa chứng minh đã chọn đúng tài khoản thụ hưởng; một payment run đã hoàn tất trong SAP cũng chưa phải bằng chứng ngân hàng đã ghi nợ. Việc kiểm chứng phải nối được dữ liệu chủ, thuộc tính hóa đơn, cấu hình thanh toán, kết quả chương trình và chứng từ ngân hàng.

Bài này thuộc module SAP_FUNCTIONAL, tập trung vào cấu hình và kiểm chứng nghiệp vụ Công nợ phải trả. Người học cần hiểu vì sao một khoản được chọn hoặc bị loại, khóa nào đang có hiệu lực và bằng chứng nào cho phép kết luận thanh toán đã hoàn thành. Tình huống thực hành là **thuong-mai — TM-08**, sử dụng dữ liệu và tệp giả lập. Bài không thực hiện thanh toán hoặc kết nối tài khoản ngân hàng thật.

Sau bài học, người học có thể:

- Kiểm tra tính phù hợp của payment method từ cấu hình đến dữ liệu nhà cung cấp và hóa đơn.
- Phân biệt payment block trên tài khoản nhà cung cấp, trên hóa đơn và các khóa kỹ thuật của payment run.
- Đọc proposal, exception và log để giải thích lựa chọn thanh toán.
- Đối chiếu PAY-08 với các hóa đơn, trạng thái clearing và hai dòng sao kê duy nhất.
- Thiết kế phép thử có kỳ vọng, kết quả thực tế và dấu vết phê duyệt riêng biệt.

## 1. Phân biệt các khái niệm điều khiển thanh toán

| Khái niệm | Câu hỏi nó trả lời | Điều không thể kết luận chỉ từ khái niệm này |
|---|---|---|
| Payment terms | Khi nào được hưởng chiết khấu hoặc đến hạn theo quy tắc đã thiết lập? | Nhà cung cấp được phép nhận tiền ngay lúc đó |
| Payment method | Thanh toán bằng cách nào, theo các điều kiện và định dạng được hỗ trợ? | Tài khoản ngân hàng và người thụ hưởng đã được xác minh |
| Payment block | Vì lý do nào một tài khoản hoặc khoản mục bị chặn thanh toán? | Mọi hình thức thanh toán đều bị chặn như nhau |
| Payment proposal | Chương trình dự kiến chọn khoản nào, trả bao nhiêu, qua phương thức/ngân hàng nào? | Tiền đã được gửi hoặc ngân hàng đã ghi nợ |
| Payment run | Quá trình thực hiện xử lý thanh toán trong SAP theo thiết kế | Mọi lệnh đều được ngân hàng chấp nhận cuối cùng |
| Payment medium | Dữ liệu đầu ra phục vụ thực hiện thanh toán | Tệp đã được ngân hàng xử lý thành công |
| Bank acknowledgement/status | Ngân hàng hoặc kênh trao đổi đang xác nhận giai đoạn nào? | Mọi mã ACK đều đồng nghĩa đã chuyển tiền |
| Bank statement | Biến động ngân hàng được ghi nhận và cần đối chiếu | Không cần kiểm tra tham chiếu hoặc chống xử lý trùng |

Trong một luồng tự động thông thường, chương trình lựa chọn open item, xác định phương thức/ngân hàng, tạo proposal để rà soát rồi xử lý payment run và đầu ra thanh toán. Cần giữ từng bằng chứng của chuỗi thay vì dùng một trạng thái tổng quát “đã trả”. [SAP Learning – Managing Payments](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-payments_a9f1072a-4f45-46db-a927-cf7f7048b97b)

Đối với bài học, có thể theo dõi chuỗi sau:

> Hóa đơn đã ghi sổ → kiểm tra điều kiện và block → proposal → rà soát/phê duyệt → payment run → payment medium → phản hồi từng lệnh → sao kê → đối chiếu hoàn tất.

Đây là mô hình kiểm soát. Vị trí phê duyệt, thời điểm tạo file và cách ghi sổ thực tế phải theo thiết kế hệ thống đang dùng; không suy ra mọi doanh nghiệp có một workflow giống hệt nhau.

## 2. Dữ kiện TM-08 được dùng trong bài

Ca chính sử dụng công ty **TM01**, tháng **06/2026**, tiền tệ **VND**, giờ Việt Nam. Thuế, chiết khấu và chênh lệch tỷ giá của ca chính đều bằng 0. Không đưa nhánh thuế giả lập, giao dịch nội bộ hoặc biến thể vốn lưu động vào các tổng thanh toán bên dưới.

### 2.1. Các hóa đơn liên quan

| Chứng từ nghiệp vụ | Nhà cung cấp | Ngày | Số tiền | Vai trò trong bài |
|---|---|---|---:|---|
| IV-81 | NCC-08 | 04/06 | 6.000.000 | Hóa đơn 60 chiếc; chưa thanh toán tại thời điểm nhận |
| IV-82 | NCC-08 | 07/06 | 4.000.000 | Hóa đơn 40 chiếc còn lại của PO-08 |
| IN-08 | VC-01 | 15/06 | 1.000.000 | Cước mua, đưa vào P2 của PAY-08 |
| Khoản cước bán đã chấp nhận của VC-02 | VC-02 | Theo hồ sơ vận tải của ca | 1.100.000 | Chưa chi; không thuộc PAY-08 |

Tổng hóa đơn NCC-08 cần thanh toán trong P1 là **10.000.000 VND**. Cộng IN-08 của VC-01, tổng PAY-08 là **11.000.000 VND**. Khoản VC-02 vẫn là khoản phải trả riêng, không được thêm vào lô chỉ vì cùng là nhà vận tải.

### 2.2. Các kiểm soát trước thanh toán

Ngày 05/06 có HOLD-08 vì đề nghị đổi tài khoản của NCC-08. Quy tắc ca mẫu yêu cầu:

- Chặn mua mới tại tổ chức M01.
- Giữ nguyên 40 chiếc chưa giao của PO-08 và công nợ đã có 6.000.000 VND.
- Trưởng mua chỉ duyệt tiếp nhận phần còn lại của đơn cũ vào 07/06; không mở quyền đặt mới.
- Kế toán khóa thanh toán độc lập đến khi kiểm soát viên xác minh qua đầu mối đã đăng ký vào 16/06.
- Bác hồ sơ đổi ngân hàng, tiếp tục sử dụng tài khoản thử cũ TK08 đã xác minh.
- Không cho người đề nghị tự gỡ khóa.

Các kiểm soát mua hàng và thanh toán có mục tiêu khác nhau. Quyền nhận nốt PO-08 không đồng nghĩa có quyền trả tiền, và việc gỡ khóa thanh toán không đồng nghĩa được tạo đơn mua mới.

Hồ sơ NCC-88 có cùng mã đăng ký mẫu DK08 nhưng khai tài khoản khác phải được chuyển xác minh trước khi cấp mã. Không dùng hồ sơ này làm đường vòng để thanh toán thay NCC-08. Tài khoản TK08 là dữ liệu thử của ca, không được thay bằng tài khoản thật.

### 2.3. Lô thanh toán mô phỏng

Ngày **18/06/2026**, NV-LAP lập PAY-08:

| Mã lệnh | Người thụ hưởng | Hóa đơn | Số tiền |
|---|---|---|---:|
| P1 | NCC-08 | IV-81 và IV-82 | 10.000.000 VND |
| P2 | VC-01 | IN-08 | 1.000.000 VND |
| **Tổng** | | | **11.000.000 VND** |

NV-DUYET kiểm tra tổng và phê duyệt trước khi gửi tệp. Người học cần giữ liên kết giữa mã nghiệp vụ này với số run, số payment document, clearing document và thông điệp thực tế của môi trường thử.

PO-08, IV-81, P1 hay PAY-08 là mã nhận diện của tình huống. Không khẳng định chúng phải là số chứng từ nội bộ do SAP cấp hoặc bắt buộc nhập nguyên chuỗi vào một trường có giới hạn khác.

## 3. Xác nhận môi trường và quyền trước khi thiết lập

Chọn trước hình thức thực hành:

| Hình thức | Được kết luận đến đâu |
|---|---|
| Chỉ đọc tài liệu và phân tích dữ liệu TM-08 | Xác định cấu hình cần kiểm tra, số tiền và hành vi kỳ vọng |
| Thử cấu hình/chạy proposal trong sandbox | Ghi nhận được kết quả chương trình trong phạm vi đã chạy |
| Chạy payment run và tệp giả lập trong sandbox | Đối chiếu được chứng từ SAP và kết quả kênh mô phỏng |
| Chưa có môi trường hoặc quyền phù hợp | Không ghi “đã chạy SAP thành công”; giữ kết quả ở mức thiết kế phép thử |

Trước mỗi lần chạy, ghi phiên bản/edition SAP, mã công ty thực tế ánh xạ với TM01, ứng dụng hoặc giao dịch được dùng, phạm vi dữ liệu thử và người thực hiện. Nếu một mã chỉ là nhãn bài tập, lập bảng ánh xạ rõ ràng trong bằng chứng.

Trong SAP S/4HANA Cloud Public Edition, **Manage Automatic Payments (F0770)** hỗ trợ lập lịch proposal/payment và xem trạng thái, danh sách, log; đầu ra payment medium có thể được xem qua Manage Payment Media. Tính năng sẵn có phải được đối chiếu với release và phạm vi triển khai. [SAP Help – Manage Automatic Payments](https://help.sap.com/docs/r/031c345485b84c8c94265be9ef61d3a8/2602.500/en-US/45698054f87c033de10000000a441470.html)

Nếu môi trường sử dụng SAP GUI và cấu hình truyền thống, cần xác nhận giao dịch và đường dẫn được cấp cho hệ thống đó. Không lấy đường dẫn của một edition làm hướng dẫn mặc định cho edition khác; hãy mở đúng configuration activity hoặc công cụ triển khai đang dùng.

Phân quyền theo ca TM-08 phải thể hiện được ít nhất: người đề nghị, người xác minh và người phê duyệt mua hàng tách nhau; người lập lô NV-LAP và người duyệt NV-DUYET tách nhau. Quyền sửa cấu hình payment method, dữ liệu ngân hàng hoặc block cần được quản lý theo vai trò thực tế, không mặc định người lập payment run được thay mọi dữ liệu này.

## 4. Kiểm tra payment method từ cấu hình đến từng khoản mục

Payment method không chỉ là một ký tự trên hóa đơn. Nó phải phù hợp với phạm vi quốc gia, mã công ty, dữ liệu nhà cung cấp, thuộc tính khoản mục và tham số lần chạy.

### 4.1. Các lớp cấu hình cần đối chiếu

SAP phân biệt thiết lập payment method theo country/region và theo company code. Nhóm thiết lập có thể quy định chiều thu/chi, dữ liệu chủ bắt buộc, tiền tệ và định dạng đầu ra; ở cấp company code có giới hạn số tiền, nhóm khoản mục và điều kiện thanh toán nước ngoài. [SAP Learning – Configuring Payment Methods for Payment Program](https://learning.sap.com/courses/detailing-the-configuration-for-the-payment-run/configuring-payment-methods-for-payment-program_c26a61d8-ddf5-41ad-8e41-c96e7dba2a41)

Khi kiểm tra TM-08, không cần tự tạo một payment method mới nếu đã có phương thức phù hợp được phê duyệt. Chọn phương thức chuyển khoản thử sẵn có, ghi lại khóa thực tế và trả lời các câu hỏi:

1. Phương thức này có được dùng cho chi tiền trong phạm vi TM01 không?
2. Nó có cho phép VND và kiểu người thụ hưởng của ca không?
3. Dữ liệu mà phương thức đòi hỏi đã đầy đủ và được xác minh chưa?
4. Các giới hạn và quy tắc nhóm có cho phép P1 10.000.000 cùng P2 1.000.000 không?
5. Định dạng đầu ra có phù hợp bộ mô phỏng đang sử dụng không?

Không lấy khóa của một payment method trong ví dụ quốc gia khác rồi coi đó là mã chuẩn cho Việt Nam. Các tên như “chuyển khoản thử” trong bài mô tả mục đích; khóa thực tế phải lấy từ môi trường thực hành.

### 4.2. Dữ liệu nhà cung cấp và thuộc tính hóa đơn

Payment method có thể được xác định ở line item. Khi không được chỉ định tại đó, chương trình xem xét dữ liệu master và tham số lần chạy theo logic áp dụng. Cần đọc dữ liệu thực tế ở cả ba nơi thay vì chỉ nhìn master record. [SAP Help – Payment Control Data (Accounts Payable)](https://help.sap.com/docs/SAP_ERP/72b431fb78a649da9c8b46951e64fb88/a84bd953189a424de10000000a174cb4.html?q=account+field+status+group&version=6.17.latest)

Nguồn trên mô tả cơ chế FI-AP của SAP ERP; khi thực hành S/4HANA cần đối chiếu tên trường và hành vi ở phiên bản đang dùng. Nó không phải hướng dẫn cho Contract Accounts Receivable and Payable hay Business ByDesign.

Bảng kiểm cho từng dòng thanh toán TM-08:

| Đối tượng | Nội dung cần xác nhận | Dấu hiệu chưa đạt |
|---|---|---|
| NCC-08 | Phương thức phù hợp, TK08 đã xác minh, không chuyển sang hồ sơ NCC-88 | Có dữ liệu thay đổi chưa được duyệt hoặc không xác định được tài khoản được chọn |
| IV-81/IV-82 | Thuộc đúng NCC-08, đúng TM01, số dư cần trả, block và payment data được kiểm tra | Chỉ xem master nhưng không kiểm tra hai invoice |
| VC-01/IN-08 | Người thụ hưởng và mã dùng cho kênh mô phỏng khớp | Mã thụ hưởng sai dù invoice và số tiền đúng |
| Run PAY-08 | Cho phép phương thức được chọn và đúng phạm vi nhà cung cấp/chứng từ | Phương thức trên item nằm ngoài phạm vi run |
| Kết quả proposal | Phương thức, ngân hàng và số tiền thực tế khớp thiết kế | Chỉ có tổng tiền đúng nhưng chi tiết sai |

Nếu tham số run có nhiều phương thức, thứ tự nhập quyết định thứ tự ưu tiên kiểm tra phương thức khả dụng. Phải đọc log trước khi kết luận hệ thống bỏ qua một phương thức mong muốn; không thử thêm hàng loạt phương thức để một khoản hết báo lỗi. [SAP Learning – Running the Payment Program](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/running-the-payment-program)

## 5. Kiểm tra house bank và tài khoản chi tiền

Phải phân biệt **ngân hàng của doanh nghiệp** dùng để chi tiền với **ngân hàng/tài khoản của người thụ hưởng**. Có dữ liệu đúng ở một phía không chứng minh phía kia đúng.

Bank determination có thể xem xét ranking order, tiền tệ, tài khoản, mức tiền và value date. Cách xác định tài khoản trung gian cũng khác giữa thiết kế tài khoản ngân hàng truyền thống và cách dùng bank reconciliation account/account symbol. Không ép nhập bank subaccount ở một trường đang được hệ thống xác định theo thiết kế khác. [SAP Learning – Configuring Bank Section for Payment Program](https://learning.sap.com/courses/detailing-the-configuration-for-the-payment-run/configuring-bank-section-for-payment-program_f2d61803-64ff-46a4-89f4-8412031cc0ed)

Trong ca thực hành, lập bản ghi nhận:

| Thành phần | Nội dung phải ghi |
|---|---|
| Paying company code | Mã chịu trách nhiệm thanh toán thực tế |
| House bank và account ID | Tài khoản thử được chọn để chi |
| Payment method và currency | Khóa phương thức thực tế; VND |
| Kết quả bank determination | Ngân hàng/tài khoản chương trình đã chọn và lý do nếu có ngoại lệ |
| Hạch toán ngân hàng | Tài khoản chi tiền trung gian và tài khoản ngân hàng theo thiết kế |
| Value date | Giá trị thực tế, không nhầm với posting date hoặc giờ ACK |

“Available amount” trong cấu hình xác định ngân hàng không tự chứng minh số dư khả dụng trực tiếp tại ngân hàng ở mọi thời điểm. Cần phân biệt giới hạn điều khiển chương trình với số dư và hạn mức được bộ phận ngân quỹ xác nhận.

TM-08 có số dư tiền đầu kỳ 20.000.000 VND và cuối kỳ 17.000.000 VND cho toàn ca. Không dùng riêng số đầu kỳ để kết luận mọi lệnh ở mọi thời điểm chắc chắn đủ tiền; còn phải xét dòng tiền và các ràng buộc tại thời điểm chi. Trong bài, đây là số kiểm soát đối chiếu cuối kỳ, không thay thế kiểm tra ngân quỹ của lần chạy.

## 6. Thiết kế payment block theo đúng phạm vi kiểm soát

### 6.1. Khóa tài khoản nhà cung cấp và khóa từng hóa đơn

Manage Payment Blocks cho phép đặt/gỡ block trên supplier account hoặc các open invoice, có lựa chọn lý do và ghi chú. Người học phải ghi rõ đang thay đổi đối tượng nào, mã công ty nào và vì sao. [SAP Help – Manage Payment Blocks](https://help.sap.com/docs/SAP_S4HANA_CLOUD/031c345485b84c8c94265be9ef61d3a8/fb5d2d65546b434e967c5f1193854380.html?locale=en-US&q=manage+supplier+line+items)

Hai phạm vi tạo ra các phép thử khác nhau trong TM-08:

| Thiết kế thử | Mục tiêu | Kỳ vọng nghiệp vụ |
|---|---|---|
| Khóa thanh toán NCC-08 trong phạm vi kế toán áp dụng | Tạm dừng trả tiền trong khi xác minh đề nghị đổi ngân hàng | IV-81 và IV-82 không được đưa tới bước thanh toán được phép, dù mua hàng đã cho nhận nốt đơn cũ |
| Chỉ khóa IV-81, không còn khóa cấp đối tác | Giữ một hóa đơn cần xử lý riêng | IV-81 bị loại/chặn; IV-82 có thể được đề xuất nếu đủ điều kiện khác |
| Gỡ khóa hóa đơn nhưng khóa tài khoản còn hiệu lực | Thử kiểm soát nhiều lớp | Không kết luận nhà cung cấp đã được thanh toán chỉ vì một invoice hết block |
| Gỡ khóa tài khoản nhưng một invoice vẫn bị khóa | Giữ sai lệch riêng của invoice | Chỉ các khoản đủ điều kiện còn lại được xem xét |

Các dòng trong bảng là nhánh thử riêng. Phải đặt lại dữ liệu và ghi trạng thái ban đầu cho mỗi nhánh; không cộng kết quả của chúng vào cùng PAY-08.

Từ “khóa cấp đối tác” trong tình huống mô tả phạm vi kiểm soát nghiệp vụ. Khi triển khai SAP phải xác định chính xác trường và cấp tổ chức thực hiện, không tự coi mọi trường block trên BP có cùng phạm vi toàn hệ thống.

### 6.2. Không đồng nhất payment block với các khóa khác

| Loại kiểm soát | Tác động cần kiểm tra | Điều vẫn phải giữ |
|---|---|---|
| Chặn mua mới tại M01 | Không tạo đơn mua mới theo quy tắc HOLD-08 | PO-08 đang mở và lịch sử mua hàng không bị xóa |
| Khóa thanh toán nhà cung cấp | Dừng thanh toán theo phạm vi đã thiết kế | Khoản phải trả vẫn tồn tại |
| Khóa thanh toán invoice | Giữ riêng một open item | Các invoice khác được đánh giá độc lập |
| Invoice Verification block | Ngăn thanh toán do sai lệch hóa đơn theo nguồn | Dấu vết sai lệch và quy trình giải phóng tại nguồn |
| Khóa do khoản/tài khoản thuộc proposal khác | Ngăn xử lý chồng chéo giữa các lần chạy | Phải tra proposal đang giữ, không coi là tranh chấp nghiệp vụ mới |
| Job hoặc run bị lỗi kỹ thuật | Chương trình chưa hoàn tất | Phải xác định phần đã ghi sổ, chưa ghi sổ và đầu ra trước khi chạy lại |

Loại block còn quyết định có thể gỡ trong bước sửa proposal hay phải xử lý tại master/nguồn Invoice Verification. Không dùng quyền sửa proposal để bỏ qua kiểm soát mà quy trình yêu cầu xử lý tại nguồn. [SAP Learning – Running the Payment Program](https://learning.sap.com/courses/configuring-additional-settings-in-financial-accounting-in-sap-s-4hana/running-the-payment-program)

### 6.3. Kiểm tra riêng thanh toán thủ công

Một payment block không mặc nhiên chặn mọi kênh thanh toán. SAP nêu trường hợp khoản đã bị block nhưng vẫn clearing được ở Post Outgoing Payments/Clear Outgoing Payments nếu cấu hình không bật Manual Payments Block. Trong Public Edition, cấu hình được KBA dẫn là **Check Payment Block Reason (101040)**. [SAP KBA 3248080 – Blocked item can still be cleared manually](https://userapps.support.sap.com/sap/support/knowledge/en/3248080)

Với yêu cầu của TM-08 “khóa thanh toán độc lập đến khi xác minh”, người thiết kế cần xác nhận cả kênh tự động lẫn kênh thủ công phù hợp phạm vi yêu cầu. Một phép thử chỉ thấy invoice không nằm trong proposal chưa chứng minh người dùng không thể trả qua kênh khác.

Không chọn block reason chỉ dựa trên ký tự quen thuộc. Ghi tên/lý do thực tế, thuộc tính cho phép gỡ trong proposal, thuộc tính chặn manual payment và quyền người thao tác. Nếu chính sách yêu cầu kiểm soát chặt hơn cấu hình hiện tại, ghi nhận khoảng thiếu để sửa theo quy trình thay đổi.

## 7. Áp dụng HOLD-08 và nhánh khóa riêng IV-81

### 7.1. Dòng thời gian của ca chính

| Mốc | Trạng thái nghiệp vụ | Bằng chứng phải kiểm tra |
|---|---|---|
| 04/06 | IV-81 đã chấp nhận 6.000.000, chưa thanh toán | Chứng từ và open item NCC-08 |
| 05/06 | HOLD-08 đình chỉ mua mới; kế toán khóa thanh toán riêng | Khóa mua tại M01 và block thanh toán đều được nhận diện |
| Trước 07/06 | Thử đặt mới 10 chiếc bị chặn | Không có PO mới hợp lệ; 40 chiếc đơn cũ vẫn còn mở |
| 07/06 | Trưởng mua cho tiếp nhận nốt PO-08; IV-82 là 4.000.000 | Phê duyệt chỉ dành cho đơn cũ; công nợ NCC-08 thành 10.000.000 |
| Trước xác minh 16/06 | Chưa được phép thanh toán NCC-08 | Cả hai invoice không được vượt kiểm soát thanh toán |
| 16/06 | Kiểm soát viên xác minh qua đầu mối đã đăng ký; bác đổi ngân hàng | Hồ sơ xác minh, TK08 cũ và người có quyền xử lý block |
| 18/06 | PAY-08 được lập/duyệt với P1 10.000.000 | Dữ liệu thụ hưởng và trạng thái block phù hợp trước thực hiện |

Nếu một proposal tạo sau 07/06 đã cho phép trả NCC-08 khi chưa có xác minh 16/06, cần điều tra sự độc lập giữa phê duyệt mua hàng và block thanh toán. Không kết luận “đã được trưởng mua duyệt nên thanh toán đúng”.

Ngược lại, nếu sau xác minh vẫn không đề xuất được IV-81/IV-82, không tự gỡ tất cả block. Có thể còn sai lệch riêng của invoice, điều kiện đến hạn, dữ liệu phương thức hoặc proposal đang giữ tài khoản. Phải đọc từng lớp.

### 7.2. Nhánh độc lập chỉ khóa IV-81

Đặt lại dữ liệu thử, không để khóa tài khoản NCC-08 còn hiệu lực. Giữ IV-81 bị block và để IV-82 không bị block. Nếu các điều kiện thanh toán khác được đáp ứng:

- IV-81: không được đề xuất trả 6.000.000 VND.
- IV-82: có thể được đề xuất trả 4.000.000 VND.
- Tổng đủ điều kiện của riêng NCC-08 trong nhánh là 4.000.000 VND.
- Công nợ kế toán trước khi có payment run vẫn là 10.000.000 VND; việc đề xuất 4.000.000 không tự xóa 6.000.000 đang bị giữ.

Sau đó thử bật lại block cấp tài khoản theo thiết kế. Kỳ vọng không được phép thanh toán cả IV-81 lẫn IV-82. Đây là phép thử chứng minh tác động của phạm vi, không phải cách “chọn một trong hai block cho tiện”.

### 7.3. Phân biệt bản nháp sai lượng với khoản phải trả đã ghi sổ

Nhánh IV-81 còn có dữ kiện dung sai số lượng bằng 0: bản nháp 61 chiếc vượt 1 chiếc, tương ứng 100.000 VND. Theo tình huống, giữ bản nháp để xử lý và chỉ ghi bản đúng 60 chiếc.

Không đưa bản 61 chiếc vào tổng phải trả hoặc đề xuất thanh toán. Không dùng nó để tăng IV-81 thành 6.100.000 rồi coi payment block đã xử lý xong sai lệch. Hai câu hỏi phải tách:

1. Có invoice nào được ghi sổ hợp lệ và tạo open item?
2. Open item hợp lệ đó có đang bị chặn thanh toán không?

Hóa đơn trùng cùng nhà cung cấp, số hóa đơn và giá trị phải bị chặn theo quy tắc ca mẫu. Khi triển khai trên SAP, cần kiểm tra kiểm soát trùng ở đúng luồng nhập; payment block không thay thế cơ chế ngăn ghi nhận trùng.

## 8. Xác định tham số payment run mà không làm sai ngày đến hạn

### 8.1. Những ngày không được dùng lẫn

Ngày chạy, posting date thanh toán, ngày giới hạn chứng từ được nhập, ngày thanh toán kế tiếp và baseline/due date có vai trò khác nhau. Đặc biệt, **Docs. Entered Up To** xét ngày tạo/nhập chứng từ, không phải posting date của invoice. [SAP Learning – Processing Automatic Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/processing-automatic-payments_d64e8937-9da9-4cd2-9e8c-093e2bb407f8)

Bộ tham số cần được ghi cho PAY-08:

| Tham số | Cách xác định trong bài thử |
|---|---|
| Run Date và Identification | Tạo cặp nhận diện thực tế, liên kết với PAY-08 ngày 18/06 |
| Posting Date | Theo kế hoạch kế toán được duyệt; kiểm tra kỳ mở |
| Company Code | TM01 hoặc mã môi trường ánh xạ rõ với TM01 |
| Payment Method | Phương thức chuyển khoản thử đã kiểm tra |
| Docs. Entered Up To | Bao quát ngày tạo thực tế của IV-81, IV-82 và IN-08 trong sandbox |
| Next Payment Date | Theo lịch chạy được người hướng dẫn công bố; đọc ảnh hưởng tới lựa chọn đến hạn |
| Supplier/Free Selection | Thu hẹp đúng NCC-08 và VC-01 cùng các khoản cần thử |
| Additional Log | Bật chi tiết phù hợp để giải thích lựa chọn và ngoại lệ |

TM-08 xác định ngày 18/06 phải lập lô, nhưng không cung cấp payment terms, baseline và ngày tạo nội bộ SAP của từng hóa đơn. Vì vậy không tự bịa một điều khoản như “NET0” hoặc tuyên bố proposal mặc định chắc chắn chọn đủ ba hóa đơn.

Trước khi chạy thực tế, người học phải đọc các giá trị này trong dữ liệu thử và xác nhận chúng phù hợp lịch thanh toán được duyệt. Nếu một invoice chưa đủ điều kiện, ghi đúng ngoại lệ; không sửa baseline hay Next Payment Date tùy ý chỉ để đạt tổng 11.000.000.

### 8.2. Phạm vi lựa chọn phải có chủ đích

PAY-08 yêu cầu P1 và P2, không phải “trả mọi khoản mở của TM01”. Bộ lọc rộng có thể vô tình đưa VC-02 vào chương trình. Khi so proposal với danh sách nghiệp vụ:

- Đối chiếu tên và mã thụ hưởng.
- Đối chiếu từng hóa đơn, số dư còn cần trả và đơn vị tiền.
- Kiểm tra khoản lạ có bị kéo vào hoặc khoản đúng bị bỏ sót.
- Kiểm tra số tiền tổng sau mọi xử lý áp dụng.

Với ca chính không có thuế, chiết khấu hoặc FX, tổng kỳ vọng của danh sách được duyệt là 6.000.000 + 4.000.000 + 1.000.000 = 11.000.000 VND. Nếu proposal khác tổng, phải giải thích bằng từng dòng; không dùng một khoản chi chung để bù đủ tổng.

## 9. Đọc proposal, exception và phê duyệt kết quả

Proposal là điểm kiểm tra trước khi tạo hệ quả thanh toán. Đừng chỉ xem một ô tổng tiền.

### 9.1. Bốn phép đối chiếu

| Phép đối chiếu | Kỳ vọng PAY-08 | Bằng chứng |
|---|---|---|
| Theo khoản mục | IV-81 6.000.000; IV-82 4.000.000; IN-08 1.000.000 | Chi tiết chứng từ và số dư |
| Theo người thụ hưởng | NCC-08 10.000.000; VC-01 1.000.000 | Nhóm thanh toán và dữ liệu thụ hưởng |
| Theo đầu ra nghiệp vụ | P1 cho hai invoice NCC-08; P2 cho IN-08 | Bảng ánh xạ proposal/payment/lệnh |
| Theo phạm vi loại trừ | Không có VC-02, bản nháp 61 chiếc hay hồ sơ NCC-88 | Proposal và bộ lọc chọn |

Để hai invoice NCC-08 hình thành P1 như tình huống, cần xác nhận chúng đáp ứng điều kiện nhóm và không bị thiết lập thanh toán riêng hoặc khác dữ liệu chi tiền. Nếu SAP tạo hai payment khác nhau, ghi nhận nguyên nhân từ cấu hình/dữ liệu và chỉnh thiết kế thử theo phê duyệt; không khẳng định “cùng supplier thì luôn tự gộp”.

Số invoice, số payment document và số file không nhất thiết bằng nhau. Danh sách PAY-08 có ba invoice và hai lệnh nghiệp vụ; số file vật lý còn phụ thuộc cách tạo đầu ra. Bộ mô phỏng có thể dùng một tệp chứa hai dòng, nhưng không được suy ra đó là định dạng ngân hàng SAP chuẩn cho mọi triển khai.

### 9.2. Xử lý ngoại lệ đúng nguyên nhân

Revise Payment Proposals hỗ trợ xem exception, thay đổi một số thông tin thanh toán và block/unblock khoản mục theo khả năng/quyền được cấp. Những thay đổi đó cần được rà soát lại trước khi thực hiện thanh toán. [SAP Help – Revise Payment Proposals](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/de567c542889063de10000000a441470.html)

Với mỗi ngoại lệ, ghi số chứng từ, thông báo đầy đủ và bước kiểm tra. Ví dụ:

- Thiếu dữ liệu ngân hàng: kiểm tra dữ liệu được xác minh và yêu cầu của phương thức.
- Không tìm được phương thức: so line item, master, tham số run và điều kiện cấu hình.
- Không tìm được house bank/account: kiểm tra bank determination và tiền tệ.
- Bị block: xác định cấp block, chủ sở hữu lý do và quy trình giải phóng.
- Không xuất hiện: kiểm tra ngày nhập, trạng thái open, selection và proposal khác.

Không xóa ngoại lệ bằng việc đổi sang một phương thức không đúng thỏa thuận. Nếu cần sửa dữ liệu, lưu bằng chứng trước/sau và tạo lại hoặc kiểm tra lại proposal theo chức năng được hỗ trợ.

### 9.3. Phê duyệt phải gắn với dữ liệu đã kiểm tra

NV-DUYET không chỉ duyệt số 11.000.000. Phạm vi cần được kiểm tra gồm P1/P2, ba invoice, người thụ hưởng, dữ liệu đã xác minh và phiên bản lô/đầu ra.

Nếu sau phê duyệt có thay đổi số tiền, beneficiary hoặc dữ liệu chi tiền quan trọng, phải xử lý lại phê duyệt theo thiết kế. Không giữ dấu duyệt cũ như bằng chứng rằng dữ liệu mới đã được xem xét. Phép thử nên chứng minh NV-LAP không thể tự hoàn tất bước phê duyệt thay NV-DUYET.

## 10. Phân biệt ghi sổ thanh toán với xác nhận ngân hàng

### 10.1. Chọn và công bố mô hình hạch toán đang kiểm thử

Trong mô hình thanh toán invoice thông thường, payment run tạo chứng từ, clearing open item và cập nhật sổ. Việc ngân hàng chấp nhận hoặc thực hiện lệnh được theo dõi qua các bước sau đó. [SAP Learning – Managing Payments](https://learning.sap.com/courses/exploring-end-to-end-business-processes-in-sap/managing-payments_a9f1072a-4f45-46db-a927-cf7f7048b97b)

Để giải thích TM-08, bài dùng mô hình kế toán giản lược có tài khoản trung gian chi tiền. Đây là mô hình học tập cần ánh xạ với thiết kế thực tế, không phải quy định mọi cấu hình SAP đều tạo đúng các dòng sau.

Khi payment run đã ghi nhận P1 và P2:

| Tác động giản lược | Nợ (VND) | Có (VND) |
|---|---:|---:|
| Giảm phải trả NCC-08 | 10.000.000 | 0 |
| Giảm phải trả VC-01 | 1.000.000 | 0 |
| Tài khoản trung gian chi tiền | 0 | 11.000.000 |

Khi sao kê xác nhận khoản chi, mô hình giản lược chuyển số liên quan từ tài khoản trung gian sang tài khoản ngân hàng. Không ghi giảm công nợ lần nữa nếu payment run đã clearing đúng các invoice.

Một thiết kế khác có thể dùng payment order hoặc chuỗi xử lý khác. Trước khi thử, ghi rõ thời điểm hệ thống tạo payment document và thời điểm clearing invoice. Không trộn mô hình đó với giả định của bảng trên khi giải thích trạng thái thực tế.

### 10.2. Cần đọc những bằng chứng nào sau run?

- Payment run có hoàn thành và có lỗi từng phần không?
- Các payment document và invoice clearing nào thực sự đã được tạo?
- Phương thức, house bank và thụ hưởng trong payment có đúng proposal được duyệt không?
- Payment medium nào đã được tạo, trạng thái gửi ra sao?
- Có lệnh nào chưa có kết quả ngân hàng dù SAP đã ghi sổ không?
- Có tài khoản trung gian còn số dư cần giải thích không?

Log và payment list là bằng chứng của xử lý SAP; dữ liệu ngân hàng là bằng chứng của thực hiện bên ngoài. Đối với S/4HANA, SAP giới thiệu Display Automatic Payment Logs, Manage Payment Media và Manage Supplier Line Items để theo dõi các phần tương ứng của luồng. [SAP Learning – Processing Automatic Payments](https://learning.sap.com/courses/explaining-the-outgoing-payment-process/processing-automatic-payments_d64e8937-9da9-4cd2-9e8c-093e2bb407f8)

Kết luận nên có hai thuộc tính riêng: **trạng thái kế toán trong SAP** và **trạng thái thực hiện lệnh tại ngân hàng**. Một câu “P1 đã clearing” không đủ để kết luận P1 đã được ngân hàng ghi nợ.

## 11. Kiểm chứng PAY-08 theo từng phản hồi mô phỏng

Chỉ dùng tệp giả lập trong môi trường thử. Các trường của dòng mẫu gồm mã lô, mã lệnh, người thụ hưởng, hóa đơn, số tiền, tiền tệ và tham chiếu gốc. Không đưa số tài khoản thật vào dữ liệu thử và không gửi tệp tới kênh ngân hàng thật.

### 11.1. Bảng dữ liệu minh họa

| Mã lô | Mã lệnh | Thụ hưởng | Hóa đơn | Số tiền VND | Tham chiếu gốc |
|---|---|---|---|---:|---|
| PAY-08 | P1 | NCC-08 | IV-81; IV-82 | 10.000.000 | P1 |
| PAY-08 | P2 | VC-01 | IN-08 | 1.000.000 | P2 |
| PAY-08R | P2R | VC-01 | IN-08 | 1.000.000 | P2 |

Dòng PAY-08R chỉ phát sinh sau kết quả từ chối P2, sửa mã thụ hưởng và duyệt lại. Bảng thể hiện lịch sử các yêu cầu gửi, không phải ba khoản tiền đều đã chi. Tổng tiền của mọi dòng yêu cầu gửi lại không phải chỉ tiêu “tiền đã ra ngân hàng”.

### 11.2. Mốc 09:00 — ACK-08 xác nhận nhận tệp

Kỳ vọng của ca: **cả P1 và P2 còn chờ kết quả**. ACK-08 chỉ xác nhận đã nhận tệp trong mô phỏng này.

Cần lưu mã ACK, mã lô liên quan và trạng thái từng lệnh. Không chuyển cả hai lệnh sang “thành công cuối cùng” chỉ vì một thông báo ở cấp file. Cũng không dùng ACK làm căn cứ ghi thêm lần giảm công nợ nếu SAP đã có payment document.

### 11.3. Mốc 09:03 — P1 mất phản hồi, P2 bị trả

Hai lệnh có hai tình trạng khác nhau:

| Lệnh | Điều đã biết | Hành động kiểm chứng |
|---|---|---|
| P1 | Chưa có phản hồi cuối cùng | Tra cứu theo P1 và tham chiếu gốc; kiểm tra sao kê/kênh mô phỏng |
| P2 | Bị trả do sai mã thụ hưởng | Giữ lý do từ chối; kiểm tra trạng thái kế toán IN-08; chuẩn bị sửa đúng dữ liệu kênh |
| Cả lô | Không được phép coi cả lô cùng thất bại | Không gửi lại nguyên PAY-08 |

“Mất phản hồi” không chứng minh P1 chưa được thực hiện. Gửi lại cả lô có thể làm P1 thành khoản chi trùng. Do đó phải truy vấn mã gốc thay vì tạo một mã P1 mới để thử lại.

Với P2, yêu cầu ca là **IN-08 còn mở** sau khi xử lý kết quả từ chối. Nếu mô hình SAP đã clearing IN-08 khi payment run, kết quả này cần một bước phục hồi kế toán được thiết kế và phê duyệt; không tự có chỉ vì ngân hàng gửi mã reject.

Đối với khoản thanh toán đã ghi sổ nhưng ngân hàng không thực hiện, quy trình Accounts Payable của SAP có bước reset và reverse payment để khôi phục các khoản liên quan. Cần xác định đúng clearing/payment document, lý do, ngày và quyền thực hiện. [SAP Help – Accounts Payable: Reset and Reverse Cleared Items](https://help.sap.com/docs/s4hana-cloud-best-practices/accounts-payable-j60-cl/reset-and-reverse-cleared-items)

Trong mô hình giản lược của bài, việc hủy ghi nhận thanh toán không thành công P2 làm tăng lại phải trả VC-01 1.000.000 và bù phần 1.000.000 đã ghi Có tài khoản trung gian. Sau xử lý, IN-08 phải được mở lại, không phát sinh thêm một invoice IN-08 mới.

Nếu hệ thống dùng mô hình chưa clearing invoice trước xác nhận ngân hàng, kiểm chứng rằng IN-08 vẫn open và không chạy thêm thao tác reversal không cần thiết. Bằng chứng phải phản ánh mô hình đã chọn.

### 11.4. Mốc 09:10 — BK-81 ghi nợ P1

BK-81 xác nhận ghi nợ **10.000.000 VND** cho P1. Đối chiếu:

1. Đúng NCC-08 và đúng tham chiếu P1.
2. Khớp IV-81 6.000.000 cùng IV-82 4.000.000.
3. Tổng hai invoice bằng 10.000.000, không có invoice khác bị clearing nhầm.
4. Chỉ có một khoản ghi nợ ngân hàng cho P1.
5. Trạng thái chờ của P1 được giải quyết bằng bằng chứng này, không bằng thao tác gửi lại.

Nếu payment run đã clearing hai invoice, sao kê cần khớp với payment/tài khoản trung gian theo thiết kế. Không ghi Nợ nhà cung cấp thêm 10.000.000 lần thứ hai.

### 11.5. Mốc 10:00 — lập PAY-08R chỉ có P2R

Sau khi sửa mã thụ hưởng VC-01 và có phê duyệt, PAY-08R chỉ chứa **P2R 1.000.000 VND**, tham chiếu **P2**. Giữ lịch sử P2 bị từ chối.

Cần xác nhận IN-08 là khoản còn phải trả hợp lệ trước khi trả lại. Không tạo thêm hóa đơn để “có cái cho chương trình chọn”, không đưa P1 vào lô mới và không đổi tài khoản NCC-08 vì lỗi mã của VC-01.

Dữ liệu sửa phải là thông tin sai đã xác định của kênh thử. Nếu phát hiện cần thay dữ liệu ngân hàng thực chất, phải đi theo quy trình xác minh và phê duyệt dữ liệu, không dùng quyền sửa payment để bỏ qua.

### 11.6. Mốc 10:15 — BK-82 và thông báo gửi lại

BK-82 ghi nợ **1.000.000 VND** cho P2R; cùng thông báo được gửi lại. Kết quả kỳ vọng:

- Một dòng sao kê duy nhất BK-81: 10.000.000.
- Một dòng sao kê duy nhất BK-82: 1.000.000.
- Thông báo BK-82 lặp lại không tạo khoản chi hoặc bút toán thứ hai.
- Tổng ghi nợ ngân hàng duy nhất là **11.000.000 VND**.
- IN-08 được xử lý thanh toán đúng một lần thành công; lịch sử P2/P2R vẫn truy vết được.

Khả năng nhận biết thông điệp trùng phụ thuộc khóa nhận diện và thiết kế tích hợp. Với bài thử, lưu cùng mã thông báo và tham chiếu gốc khi gửi lại, rồi kiểm tra dữ liệu và sổ. Không chỉ nhìn giao diện báo “đã nhận” mà bỏ qua số bút toán đã phát sinh.

## 12. Không nhầm lỗi chương trình với từ chối ngân hàng

Một run không chọn invoice, một background job bị dừng và một lệnh ngân hàng bị trả là ba sự kiện khác nhau.

SAP nêu một số nguyên nhân không chọn chứng từ: ngày tạo nằm sau Docs. Entered Up To, khoản đã cleared, phạm vi chọn không đúng hoặc nhà cung cấp đang nằm trong proposal khác. Cần đọc log trước khi sửa block hay lập lại run. [SAP KBA 2859675 – Manage Automatic Payments does not select documents](https://userapps.support.sap.com/sap/support/knowledge/en/2859675)

| Hiện tượng | Hướng kiểm tra đầu tiên | Không được suy ra |
|---|---|---|
| IV-82 không xuất hiện trong proposal | Ngày tạo, selection, trạng thái open, proposal khác | Chắc chắn bị khóa cùng IV-81 |
| Có exception “phương thức không hợp lệ” | Payment method và dữ liệu/cấu hình liên quan | Nhà cung cấp không có công nợ |
| Chương trình không chọn supplier | Bộ lọc, kiểu block, proposal đang giữ | Cần gỡ mọi khóa của supplier |
| Job bị hủy hoặc run failed | Log, số chứng từ đã tạo, trạng thái đầu ra | Chưa có bất kỳ tác động kế toán nào |
| SAP đã tạo medium nhưng chưa có ACK | Trạng thái chuyển/gửi và tham chiếu | Ngân hàng đã từ chối |
| ACK nhận file nhưng P1 mất phản hồi | Truy vấn P1, trạng thái ngân hàng và sao kê | Có thể gửi lại cả file |
| P2 bị trả | Lý do ở cấp lệnh, IN-08 và payment document | P1 cũng bị trả |
| BK-82 gửi lại | Mã thông báo và bút toán đã xử lý | Có thêm một khoản chi mới |

Trong một số trạng thái run/proposal thất bại, Manage Automatic Payments có thao tác xóa output/proposal để giải phóng các khoản đang bị giữ cho xử lý tiếp. Đây là chức năng phục hồi theo trạng thái cụ thể, không phải lệnh thu hồi tiền đã gửi ra ngân hàng. [SAP Help – Resetting Unsuccessful Payments or Proposals](https://help.sap.com/docs/sap_s4hana_cloud/031c345485b84c8c94265be9ef61d3a8/26996f2bdf2f4dc0bbc318db34eeb203.html?q=payment+media)

Trước khi dùng chức năng phục hồi, xác định phần nào đã được ghi sổ, đã tạo file hoặc đã được kênh mô phỏng tiếp nhận. Nếu kết quả bên ngoài chưa rõ, giữ tham chiếu và tra cứu; không coi việc xóa output trong ứng dụng là bằng chứng ngân hàng chưa nhận lệnh.

## 13. Đối chiếu công nợ và tiền tại cuối ca

Tại mốc chốt **23:59 ngày 30/06/2026**, số kiểm soát của TM-08 là:

| Đối tượng | Tổng phải trả của phần liên quan | Chi thành công duy nhất | Phải trả còn lại |
|---|---:|---:|---:|
| NCC-08 | 10.000.000 | 10.000.000 qua P1/BK-81 | 0 |
| VC-01 | 1.000.000 | 1.000.000 qua P2R/BK-82 | 0 |
| VC-02 | 1.100.000 | 0 | 1.100.000 |
| **Tổng** | **12.100.000** | **11.000.000** | **1.100.000** |

Bảng tổng hợp không bỏ qua lịch sử P2: nó phân loại P2 là lần gửi bị từ chối, không phải khoản chi thành công. Khi đọc sổ, cần thấy các bước reset/reverse nếu mô hình đã ghi sổ P2 trước đó, và không còn tác động treo sai do lần gửi thất bại.

Một hồ sơ đối chiếu đạt cần nối được:

> IV-81 + IV-82 → P1 → payment/clearing thực tế → BK-81.  
> IN-08 → P2 bị trả → phục hồi phù hợp → P2R → BK-82.

Tiền của toàn ca có thu khách RC-08 8.000.000 và chi ngân hàng duy nhất 11.000.000, nên dòng tiền thuần là **âm 3.000.000 VND**. Với tiền đầu kỳ 20.000.000, tiền cuối kỳ là **17.000.000 VND**. Không cộng thêm P2 1.000.000 bị từ chối hoặc thông báo BK-82 lặp lại vào tiền chi.

Các số này chỉ là kiểm soát tổng. Tổng đúng vẫn có thể che việc thanh toán nhầm invoice hoặc sai thụ hưởng. Phải kiểm tra cả chi tiết, clearing, trạng thái lệnh và tài khoản trung gian theo mô hình thực tế.

Nếu xem open item tại ngày khác, ghi lại key date. Một khoản đã được clearing ngày 18/06 có thể còn mở trong báo cáo tại ngày trước đó; không dùng danh sách “hiện tại” để thay cho báo cáo tại mốc chốt cần kiểm chứng.

SAP mô tả cách kết quả open item phụ thuộc Open on Key Date ngay cả khi dữ liệu hiện tại đã có clearing number. Khi đối chiếu, phải giữ cả key date và clearing date. [SAP KBA 3169351 – Cleared Items Are Displayed As Open](https://userapps.support.sap.com/sap/support/knowledge/en/3169351)

## 14. Kịch bản kiểm thử và hồ sơ bằng chứng

Các kết quả dưới đây là **kỳ vọng của bài**, chưa phải kết quả đã chạy trên một hệ thống SAP. Điền quan sát thực tế và bằng chứng sau khi thử. Các nhánh độc lập phải đặt lại dữ liệu; không chạy nối tiếp rồi cộng số dư của chúng.

| Mã thử | Thiết lập/đầu vào | Kỳ vọng | Kết quả thực tế |
|---|---|---|---|
| PM-01 | Kiểm tra phương thức chuyển khoản thử, VND, TM01 | Có đủ cấu hình, dữ liệu bắt buộc và ánh xạ đầu ra | Chưa thực hiện |
| BL-01 | HOLD-08 còn hiệu lực, chưa xác minh 16/06 | Không thanh toán NCC-08; vẫn giữ công nợ và đơn cũ | Chưa thực hiện |
| BL-02 | Chỉ IV-81 bị block; không có block cấp đối tác; các điều kiện khác đủ | IV-81 bị giữ; IV-82 có thể được đề xuất 4.000.000 | Chưa thực hiện |
| BL-03 | Thêm block tài khoản theo thiết kế vào nhánh thử | Cả hai invoice NCC-08 không vượt kiểm soát thanh toán | Chưa thực hiện |
| BL-04 | Kiểm tra kênh thủ công trong phạm vi yêu cầu khóa | Không cho vượt block nếu chính sách và cấu hình yêu cầu chặn kênh này | Chưa thực hiện |
| PR-01 | PAY-08 sau xác minh, đúng ngày/selection và điều kiện thanh toán | Đối chiếu được ba invoice, hai lệnh nghiệp vụ, tổng 11.000.000 | Chưa thực hiện |
| PR-02 | Người NV-LAP thử tự hoàn tất phần duyệt của NV-DUYET | Không vượt được phân tách trách nhiệm đã thiết kế | Chưa thực hiện |
| BN-01 | ACK-08 lúc 09:00 | Cả hai lệnh chờ kết quả | Chưa thực hiện |
| BN-02 | 09:03 mất phản hồi P1, từ chối P2 | Không gửi lại P1; IN-08 còn mở sau phục hồi phù hợp | Chưa thực hiện |
| BN-03 | BK-81 lúc 09:10 | Khớp P1 và hai invoice NCC-08 đúng một lần | Chưa thực hiện |
| BN-04 | PAY-08R lúc 10:00 | Chỉ P2R 1.000.000, tham chiếu P2, được duyệt lại | Chưa thực hiện |
| BN-05 | BK-82 lúc 10:15 và cùng thông báo gửi lại | Chỉ một khoản ghi nợ 1.000.000 và không thêm bút toán trùng | Chưa thực hiện |
| RE-01 | Đối chiếu tại 23:59 ngày 30/06 | NCC-08/VC-01 bằng 0; VC-02 còn 1.100.000; chi ngân hàng 11.000.000 | Chưa thực hiện |

### Mẫu ghi nhận một phép thử

> **Mã phép thử và nhánh dữ liệu:**  
> **Môi trường, phiên bản, ứng dụng/giao dịch:**  
> **Người thực hiện và quyền:**  
> **Nhà cung cấp, company code và currency:**  
> **Trạng thái trước thử:**  
> **Payment method/block reason thực tế:**  
> **Run date, identification và selection:**  
> **Kỳ vọng:**  
> **Quan sát thực tế, log và thông báo:**  
> **Invoice/payment/clearing document liên quan:**  
> **Mã file/lệnh/phản hồi/sao kê:**  
> **Kết luận từng tiêu chí:**  
> **Thay đổi đã được phê duyệt và trạng thái sau thử:**

Kết thúc thực hành, xác nhận không còn job, proposal hoặc tệp thử chờ gửi ngoài ý muốn. Không tự xóa lịch sử để đưa dữ liệu về “sạch”. Khi hoàn tất PO-08 và xem xét ngừng dùng hồ sơ nhà cung cấp, đối chiếu công nợ trước, giữ lịch sử và xử lý trạng thái dữ liệu theo quy trình; việc hết nhu cầu mua không tự xóa nghĩa vụ kế toán.

## 15. Bài tập tự đối chiếu

Dùng đúng dữ kiện TM-08. Bài 2 là nhánh độc lập chỉ khóa IV-81; các bài khác dùng ca chính. Không đưa nhánh thuế hoặc biến thể vốn lưu động vào phép tính.

### Bài 1 — Phê duyệt nhận hàng có mở thanh toán không?

Ngày 07/06, trưởng mua duyệt tiếp nhận 40 chiếc còn lại của PO-08. IV-81 và IV-82 đã được ghi nhận theo ca, nhưng kiểm soát viên chưa xác minh đề nghị đổi tài khoản.

1. Công nợ NCC-08 là bao nhiêu?
2. Có được coi phê duyệt ngày 07/06 là căn cứ trả tiền không?
3. Cần kiểm chứng riêng những trạng thái nào?

### Bài 2 — Chỉ một invoice bị khóa

Đặt lại dữ liệu, bỏ block cấp đối tác theo thiết lập của nhánh; chỉ IV-81 còn payment block. Giả định các điều kiện ngày, phương thức và ngân hàng đều được đáp ứng.

1. Khoản nào có thể được đề xuất và số tiền bao nhiêu?
2. Công nợ NCC-08 trước khi thực hiện payment run là bao nhiêu?
3. Nếu IV-82 vẫn không xuất hiện, có thể kết luận ngay block của IV-81 đã chặn toàn bộ supplier không?

### Bài 3 — Tổng proposal đúng nhưng dữ liệu thụ hưởng sai

Proposal tổng cộng 11.000.000 VND. P1 đã chọn dữ liệu từ hồ sơ mới NCC-88 thay vì hồ sơ NCC-08/TK08 đã xác minh.

1. Có thể phê duyệt vì tổng tiền đúng không?
2. Những bằng chứng nào phải được đối chiếu lại?
3. Vì sao không nên sửa ngay dữ liệu để “cho khớp” mà bỏ qua xác minh?

### Bài 4 — Kết quả lô không đồng nhất

09:03, P1 mất phản hồi, P2 bị trả do sai mã thụ hưởng. Một người đề nghị gửi lại PAY-08 để xử lý nhanh.

1. Rủi ro cụ thể là gì?
2. Cần làm gì với P1?
3. Cần kiểm tra gì để IN-08 có thể được đưa vào P2R đúng cách?
4. PAY-08R có bao nhiêu lệnh và tổng bao nhiêu?

### Bài 5 — Kiểm tra số cuối kỳ

BK-81 ghi nợ 10.000.000, BK-82 ghi nợ 1.000.000; BK-82 được gửi lại cùng thông báo. P2 cũ bị từ chối. VC-02 chưa được chi.

1. Tổng chi thành công duy nhất là bao nhiêu?
2. Tổng phải trả còn lại của NCC-08, VC-01 và VC-02 là bao nhiêu?
3. Với thu khách 8.000.000 và tiền đầu kỳ 20.000.000, tiền cuối kỳ bao nhiêu?
4. Tổng tiền đúng đã đủ chứng minh mọi invoice được clearing đúng chưa?

## 16. Gợi ý đối chiếu

### Bài 1

Công nợ NCC-08 là **10.000.000 VND**, gồm IV-81 6.000.000 và IV-82 4.000.000. Chưa có căn cứ mở thanh toán chỉ từ phê duyệt nhận nốt đơn cũ. Cần kiểm tra độc lập trạng thái mua mới, quyền tiếp nhận PO-08 và block thanh toán đến khi xác minh ngày 16/06.

### Bài 2

IV-82 có thể được đề xuất **4.000.000 VND**; IV-81 vẫn bị giữ **6.000.000 VND**. Trước payment run, tổng phải trả vẫn **10.000.000 VND**.

Không kết luận ngay block của IV-81 ảnh hưởng toàn bộ supplier. Kiểm tra block cấp tài khoản còn sót, ngày tạo/đến hạn, selection, phương thức, bank determination và proposal khác đang giữ. Dùng log để xác định nguyên nhân thực tế.

### Bài 3

Chưa được phê duyệt. Phải kiểm tra mã supplier/người thụ hưởng, quan hệ invoice với NCC-08, dữ liệu TK08 đã xác minh, lịch sử đề nghị đổi ngân hàng và ánh xạ đầu ra.

NCC-88 cùng DK08 nhưng khai tài khoản khác đang thuộc luồng xác minh trước cấp mã. Chỉnh dữ liệu trực tiếp chỉ để tổng và hình thức khớp sẽ bỏ qua kiểm soát nguồn. Cần xử lý sai lệch và rà soát/phê duyệt lại kết quả đúng.

### Bài 4

Gửi lại cả lô có thể làm **P1 bị chi hai lần** vì mất phản hồi không có nghĩa chưa thực hiện. Tra cứu P1 theo mã gốc và đối chiếu BK-81, không tạo thêm P1 mới.

Với P2, giữ lý do từ chối, xác nhận không có khoản chi thành công, kiểm tra IN-08 và phục hồi clearing/payment phù hợp nếu SAP đã ghi sổ. Sửa đúng mã thụ hưởng, duyệt lại và chỉ tạo **P2R 1.000.000 VND** trong PAY-08R, tham chiếu P2. Không tạo thêm invoice.

### Bài 5

Tổng chi duy nhất: **10.000.000 + 1.000.000 = 11.000.000 VND**. P2 bị từ chối và BK-82 gửi lại không làm tăng tổng chi.

NCC-08 còn **0**, VC-01 còn **0**, VC-02 còn **1.100.000 VND**. Tiền cuối kỳ: **20.000.000 + 8.000.000 − 11.000.000 = 17.000.000 VND**.

Tổng đúng chưa đủ. Cần kiểm tra đúng invoice, đúng thụ hưởng, số lần ghi nợ, clearing, lịch sử P2/P2R và tài khoản trung gian. Chỉ khi các bằng chứng này khớp mới kết luận hoàn tất phạm vi thanh toán của ca.
