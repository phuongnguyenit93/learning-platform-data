# Kiểm chứng hai phía khi hệ thống đích đã ghi sổ nhưng phản hồi bị mất

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện tình huống kết quả tích hợp chưa xác định khi hệ thống đích có thể đã ghi nhận giao dịch nhưng bên gửi không nhận được phản hồi.
2. Phân biệt khóa nghiệp vụ/idempotency key, mã thông điệp, correlation ID và mã chứng từ đích; chọn khóa đủ thành phần để phân biệt đối tác và tổ chức.
3. Thiết kế kiểm chứng hai phía bằng nhật ký bên gửi, trung gian tích hợp và trạng thái chứng từ có thẩm quyền tại hệ thống đích.
4. Xây dựng quy tắc xử lý khi gửi lại: cùng khóa và cùng nội dung thì trả lại kết quả cũ; cùng khóa nhưng nội dung thay đổi thì trả xung đột; khóa khác thì xử lý độc lập.
5. Phân biệt biên nhận kỹ thuật với xác nhận nghiệp vụ, xử lý phản hồi đến muộn và ngăn một yêu cầu bị tạo chứng từ nhiều lần.
6. Thiết kế cơ chế xử lý đồng thời, kết quả một phần, tạm ngừng chờ xác minh, sự kiện sai thứ tự và cập nhật đồng thời bằng kiểm soát phiên bản.
7. Xác định cách theo dõi tải, thời gian phản hồi, yêu cầu chưa rõ kết quả, hàng đợi tồn đọng và các giới hạn vận hành.
8. Chuẩn bị bằng chứng cho nhóm phát triển, tích hợp và vận hành để có thể giải thích mỗi yêu cầu từ lúc nhận đến kết quả nghiệp vụ cuối cùng.

Bài thuộc chương **Thiết kế tích hợp** của **ERP_IMPLEMENTATION**. Module tập trung lập kế hoạch và triển khai ERP từ lựa chọn giải pháp, khảo sát chênh lệch đến nghiệm thu và hỗ trợ vận hành; tổ chức tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban và chuyển đổi hệ thống. Trong tích hợp ERP, một request có thể đi qua đối tác, API gateway, middleware/iFlow và SAP. Hệ thống đích có thể đã commit đơn hàng nhưng phản hồi bị mất trên đường quay về. Nếu bên gửi coi timeout là thất bại chắc chắn rồi tạo mới, dữ liệu có thể bị nhân đôi. Nếu bên gửi không làm gì và coi request là thành công, giao dịch có thể bị bỏ sót. Bài học tập trung vào kiểm chứng trạng thái ở cả hai phía trước khi quyết định.

## 1. Vấn đề: timeout không chứng minh giao dịch thất bại

Một tình huống thường gặp:

1. Đối tác gửi yêu cầu tạo chứng từ.
2. Middleware nhận, chuyển đổi dữ liệu và gọi API hệ thống đích.
3. SAP ghi nhận chứng từ thành công.
4. Phản hồi từ SAP hoặc từ middleware bị mất, chậm hoặc không tới được đối tác.
5. Đối tác hết thời gian chờ và chỉ biết rằng chưa nhận được kết quả.

Ở thời điểm này, bên gửi không thể kết luận giao dịch thất bại. Có ít nhất ba khả năng:

- Hệ thống đích chưa nhận hoặc chưa xử lý yêu cầu.
- Hệ thống đích đã nhận nhưng chưa commit.
- Hệ thống đích đã commit, nhưng phản hồi bị mất trên đường truyền hoặc bên trung gian chưa lưu được kết quả.

Trạng thái thứ ba là nguồn gây duplicate phổ biến. Gửi lại một lệnh tạo mới theo cách không có kiểm soát có thể tạo đơn thứ hai cho cùng một yêu cầu nghiệp vụ.

### 1.1. Phân biệt trạng thái truyền và trạng thái nghiệp vụ

| Trạng thái | Điều có thể kết luận | Điều chưa thể kết luận |
|---|---|---|
| Request chưa được gửi | Chưa có bằng chứng đích đã nhận | Không có chứng từ ở đích nếu chưa từng có đường xử lý khác |
| Đã gửi nhưng không có ACK | Chưa biết trung gian/đích đã nhận hay chưa | Không được kết luận giao dịch thất bại |
| Có ACK kỹ thuật | Thành phần nhận đã tiếp nhận thông điệp theo hợp đồng ACK | Chưa chứng minh đơn hàng đã được tạo hoặc ghi nhận |
| Đích đã commit, phản hồi mất | Chứng từ có thể đã tồn tại ở đích | Bên gửi chưa có kết quả cuối để thông báo |
| Có phản hồi nghiệp vụ thành công | Đích xác nhận kết quả và mã chứng từ theo hợp đồng | Vẫn cần xử lý phản hồi lặp/đến muộn có kiểm soát |
| Có phản hồi nghiệp vụ từ chối | Đích xác nhận yêu cầu không được chấp nhận theo lý do cụ thể | Cần xác định có thể sửa và gửi lại bằng thao tác nào |
| Kết quả chưa xác định | Chưa đủ bằng chứng để chọn thành công hay thất bại | Không được tự động tạo mới hoặc tự động báo thành công |

Một timeout là sự kiện ở tầng giao tiếp. Nó không phải là trạng thái nghiệp vụ của đơn hàng.

### 1.2. ACK kỹ thuật và xác nhận nghiệp vụ

Cần phân biệt hai loại phản hồi:

- **ACK kỹ thuật/transport acknowledgement:** xác nhận thông điệp đã tới một thành phần nhận, được lưu vào hàng đợi hoặc qua bước kiểm tra kỹ thuật.
- **Phản hồi nghiệp vụ/business acknowledgement:** xác nhận yêu cầu đã được xử lý, chấp nhận hoặc từ chối; nếu thành công, thường kèm số chứng từ và trạng thái đích.

Ví dụ trong nhánh EDI-12, ACK-12 lúc 10:00 chỉ xác nhận tệp đã tới. ORD-12 lúc 10:02 mới cho biết đơn SO-8201 và kết quả từng dòng. Không được dùng ACK-12 làm bằng chứng rằng cả hai dòng đã được chấp nhận.

## 2. Định danh yêu cầu: khóa nghiệp vụ khác mã thông điệp

Để nhận biết một yêu cầu được gửi lại, cần một khóa ổn định đại diện cho ý định nghiệp vụ. Mã thông điệp chỉ nhận diện một lần truyền cụ thể.

### 2.1. Các loại định danh

| Định danh | Vai trò | Có thay đổi khi gửi lại không? |
|---|---|---|
| Business key / Idempotency key | Nhận diện cùng một ý định tạo nghiệp vụ | Giữ nguyên nếu vẫn là cùng yêu cầu tạo |
| Message ID | Nhận diện một thông điệp/lượt truyền | Có; mỗi lần truyền có thể có ID mới |
| Correlation ID | Liên kết các thông điệp và sự kiện thuộc cùng một luồng xử lý | Thường giữ nguyên trong cùng một yêu cầu logic |
| Target document ID | Nhận diện chứng từ đã được tạo ở hệ thống đích | Do hệ thống đích cấp, ví dụ SO-8101 |
| Payload fingerprint/hash | So sánh nội dung nghiệp vụ đã chuẩn hóa | Giữ nguyên khi nội dung nghiệp vụ không đổi |
| Attempt/retry number | Theo dõi lần thử | Tăng theo mỗi lần thử |

Trong ca PO-4711:
- Khóa nghiệp vụ gồm hệ thống nguồn EXT, đối tác, tổ chức bán VN01, loại thao tác tạo và số PO.
- Mã thông điệp phân biệt từng lượt gửi: MSG-A1, MSG-A2, MSG-A3.
- Correlation ID của luồng A là COR-A; luồng B là COR-B.
- Số chứng từ đích là SO-8101 hoặc SO-8102.

Không dùng riêng PO-4711 làm khóa vì hai đối tác A và B đều có thể có PO-4711. Không dùng riêng MSG-A1/MSG-A2 vì chúng khác nhau khi gửi lại cùng yêu cầu. Không dùng riêng tổng tiền vì hai đơn khác nhau có thể cùng tổng giá trị.

### 2.2. Thành phần của khóa nghiệp vụ

Với hợp đồng mô phỏng, khóa tạo có dạng:

~~~text
SourceSystem + Partner + SalesOrganization + OperationType + PurchaseOrderNumber
~~~

Giá trị:
- SourceSystem: EXT.
- Partner: đối tác A hoặc B.
- SalesOrganization: VN01.
- OperationType: CREATE.
- PurchaseOrderNumber: PO-4711.

Khóa phải được tạo từ các trường có ý nghĩa và phạm vi duy nhất theo hợp đồng tích hợp. Nếu số PO chỉ duy nhất trong một đối tác, phải giữ cả đối tác. Nếu đối tác có thể hoạt động ở nhiều tổ chức bán, phải giữ tổ chức bán. Nếu cùng số PO được dùng cho nhiều loại thao tác, phải phân biệt CREATE với CHANGE/CANCEL.

Không chuẩn hóa làm mất thông tin định danh. Ví dụ, bỏ tiền tố hoặc dấu phân cách có thể làm hai đối tác hoặc hai đơn khác nhau thành cùng một khóa.

### 2.3. Chuẩn hóa payload trước khi so sánh

Payload fingerprint cần được tạo từ nội dung nghiệp vụ đã chuẩn hóa theo hợp đồng:

- Chuẩn hóa số lượng và đơn vị tính.
- Chuẩn hóa mã hàng theo quy tắc đã duyệt.
- Chuẩn hóa thứ tự dòng hoặc sắp xếp dòng theo khóa dòng ổn định.
- Chuẩn hóa tiền tệ, độ chính xác và giá trị số.
- Chuẩn hóa các trường mặc định có ý nghĩa tương đương.
- Không bỏ qua trường có ảnh hưởng tới nghĩa vụ nghiệp vụ.

Trong PO-4711:
- Dòng 10: M1, 3 chiếc × 100.000 đồng = 300.000 đồng.
- Dòng 20: M2, 5 chiếc × 80.000 đồng = 400.000 đồng.
- Tổng: 700.000 đồng, không thuế.

Khi so nội dung, phải so các dòng sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Nếu M2 thay từ 5 thành 6 chiếc, đó là nội dung nghiệp vụ khác, dù business key vẫn giống.

Không dùng hash của JSON thô nếu thứ tự thuộc tính, cách biểu diễn số hoặc thứ tự dòng có thể thay đổi mà không làm thay đổi ý nghĩa. Ngược lại, không bỏ trường quan trọng khỏi fingerprint để hai payload khác nhau bị coi là giống nhau.

## 3. Quy tắc idempotency cho yêu cầu tạo

Idempotency bảo đảm cùng một ý định nghiệp vụ khi được gửi nhiều lần không tạo nhiều tác động nghiệp vụ ngoài mong muốn.

### 3.1. Bảng quyết định theo khóa và nội dung

| Business key | Payload fingerprint | Trạng thái đích | Hành vi mong đợi |
|---|---|---|---|
| Chưa tồn tại | Hợp lệ | Chưa có chứng từ | Xử lý tạo mới và lưu kết quả |
| Đã tồn tại | Giống lần đầu | Đã tạo thành công | Trả lại kết quả cũ và target document ID |
| Đã tồn tại | Khác lần đầu | Đã tạo thành công | Trả xung đột; không âm thầm sửa đơn |
| Đang được xử lý | Giống lần đầu | Chưa có kết quả cuối | Trả đang xử lý hoặc cho truy vấn lại; không tạo song song |
| Đang được xử lý | Khác lần đầu | Chưa có kết quả cuối | Giữ xung đột/chờ; không tạo request thứ hai |
| Chưa xác định | Bất kỳ | Có thể đã commit | Tra cứu đích trước khi retry |
| Khóa khác | Có thể cùng số PO | Chưa có chứng từ theo khóa đó | Xử lý độc lập nếu hợp đồng cho phép |

Quy tắc quan trọng:

- Cùng khóa + cùng nội dung: trả lại cùng kết quả nghiệp vụ.
- Cùng khóa + nội dung khác: trả xung đột theo hợp đồng.
- Khóa khác: xử lý độc lập, kể cả khi số PO giống nhau.

### 3.2. Vì sao A3 phải bị từ chối?

MSG-A3 dùng cùng khóa tạo của A nhưng thay M2 từ 5 lên 6 chiếc. Đây không còn là lần gửi lại nguyên trạng. Nếu hệ thống âm thầm cập nhật SO-8101, bên gửi có thể tưởng đây là retry trong khi thực tế đã thay đổi đơn.

Theo hợp đồng ca chính, A3 phải trả xung đột. Nếu muốn thay đổi đơn, đối tác phải dùng thao tác thay đổi có thẩm quyền, có phiên bản và quy trình riêng. Không tái sử dụng CREATE để ngụy trang CHANGE.

### 3.3. Lưu trạng thái idempotency bền vững

Bảng khóa trong bộ nhớ của iFlow hoặc middleware không đủ làm bằng chứng cuối. Trạng thái có thể mất khi worker khởi động lại, cache hết hạn hoặc một instance khác nhận request.

Cần có nơi lưu bền vững và tra cứu được, thường gồm:
- Business key đã chuẩn hóa.
- Payload fingerprint và mapping/version.
- Trạng thái xử lý.
- Target document ID nếu đã tạo.
- Message ID, correlation ID và các attempt.
- Thời điểm nhận, gửi đích, commit, phản hồi.
- Mã kết quả và thông tin lỗi.
- Liên kết tới log/bằng chứng.

Nếu có thể, việc ghi khóa chống trùng và tạo chứng từ nên nằm trong cùng ranh giới transaction ở hệ thống có thẩm quyền. Nếu giao dịch đi qua nhiều hệ thống và không thể có transaction phân tán, dùng durable inbox/outbox, khóa duy nhất, tra cứu chứng từ đích và quy trình reconciliation để khép kín khoảng trống giữa các bước.

Không tuyên bố exactly-once chỉ vì middleware có bảng khóa. Cần xác định ranh giới bảo đảm: từ nguồn tới middleware, từ middleware tới SAP, hay cả side effect và phản hồi về đối tác.

## 4. Kiểm chứng hai phía trước khi gửi lại

Khi không có phản hồi cuối, bên gửi và bên tích hợp cần kiểm chứng cả trạng thái request lẫn trạng thái chứng từ tại hệ thống đích.

### 4.1. Bằng chứng phía gửi

Lưu:
- Business key và các thành phần tạo khóa.
- Message ID của từng lượt gửi.
- Correlation ID.
- Payload fingerprint sau chuẩn hóa.
- Thời điểm gửi và endpoint/đối tác nhận theo cấu hình đã xác minh.
- ACK kỹ thuật hoặc timeout.
- Trạng thái retry, attempt và người/hệ thống khởi chạy.
- Phản hồi đã nhận, kể cả phản hồi đến muộn.

### 4.2. Bằng chứng phía trung gian tích hợp

Lưu:
- Thời điểm nhận request.
- Kết quả xác thực đối tác và kiểm tra schema.
- Business key đã tính.
- Payload fingerprint.
- Kết quả kiểm tra duplicate/idempotency.
- Message ID/correlation ID khi chuyển tiếp.
- Request/response kỹ thuật tới SAP.
- Trạng thái hàng đợi, retry và dead-letter.
- Trạng thái lưu kết quả và gửi phản hồi.

Log phải cho biết middleware đã gọi SAP hay chưa, nhưng không thay thế bằng chứng chứng từ ở SAP.

### 4.3. Bằng chứng phía SAP/hệ thống đích

Tra cứu bằng các trường có thẩm quyền:
- External reference/source system.
- Đối tác bán/mua.
- Tổ chức bán hoặc pháp nhân.
- Số PO nguồn và loại thao tác.
- Ngày/giờ tạo.
- Mã chứng từ SAP.
- Dòng hàng, số lượng, đơn vị, giá và tổng tiền.
- Trạng thái chứng từ.
- Người/tài khoản tích hợp tạo chứng từ.
- Liên kết tới log hoặc correlation reference nếu nền tảng hỗ trợ.

Phải xác minh chứng từ đúng với business key và payload, không chỉ thấy một chứng từ có cùng số PO hoặc cùng tổng tiền.

### 4.4. Quy trình quyết định

~~~mermaid
flowchart TD
    A["Không nhận được phản hồi cuối"] --> B["Giữ request ở trạng thái UNKNOWN"]
    B --> C["Tra cứu theo business key tại hệ thống đích"]
    C --> D{"Có đúng một chứng từ khớp khóa và payload?"}
    D -- "Có" --> E["Liên kết target document ID và trả lại kết quả cũ"]
    D -- "Không có" --> F{"Đã xác minh đích chưa commit?"}
    F -- "Có" --> G["Retry cùng business key và payload"]
    F -- "Chưa rõ" --> H["Tiếp tục đối chiếu hoặc chuyển người xử lý"]
    D -- "Có nhiều hoặc nội dung khác" --> I["Cô lập xung đột, dừng tạo mới"]
    E --> J["Lưu bằng chứng hai phía"]
    G --> J
    H --> J
    I --> J
~~~

Nếu tra cứu cho thấy đúng một chứng từ đã commit, không tạo mới; trả lại số chứng từ và kết quả nghiệp vụ. Nếu không có chứng từ và đã xác minh không commit, có thể retry cùng khóa. Nếu không xác định được, giữ UNKNOWN và chuyển hàng đợi xác minh. Nếu có nhiều chứng từ hoặc nội dung khác, dừng tự động và điều tra duplicate/conflict.

### 4.5. Không có kết quả tra cứu cũng cần được diễn giải cẩn thận

Một truy vấn không thấy chứng từ chưa luôn chứng minh chưa commit. Có thể:
- Chứng từ chưa được index hoặc chưa hiển thị trong API tra cứu.
- Đọc từ replica chậm đồng bộ.
- Bộ lọc truy vấn sai tổ chức hoặc sai trạng thái.
- External reference chưa được lưu ở trường dự kiến.
- Tài khoản tích hợp không có quyền xem chứng từ.
- Request vẫn đang xử lý bất đồng bộ.

Cần xác định độ trễ nhất quán, nguồn tra cứu có thẩm quyền và khả năng truy cập đầy đủ. Không kết luận “không có” từ một truy vấn bị giới hạn quyền hoặc chưa đủ điều kiện đọc.

## 5. Đường trả kết quả phải đúng đối tác

Có kết quả đúng tại SAP nhưng gửi phản hồi cho sai đối tác vẫn là lỗi nghiêm trọng.

Đường trả kết quả phải dựa trên hồ sơ đối tác đã xác minh:
- Partner ID và cấu hình endpoint/route được phê duyệt.
- Quan hệ giữa request, correlation ID và response.
- Chứng thư/credential hoặc cơ chế xác thực phù hợp.
- Quyền nhận kết quả theo hợp đồng.
- Không tin một callback URL tùy ý do payload gửi lên nếu chưa được xác minh.
- Không để đối tác B nhận số chứng từ của A chỉ vì hai bên dùng cùng số PO.

Trong PO-4711:
- A có COR-A và phải nhận SO-8101.
- B có COR-B và phải nhận SO-8102.
- A mua cho A-01; B mua cho B-01. Phải giữ đúng quan hệ đối tác và đối tượng mua/nhận đã xác minh trong hồ sơ của từng bên.
- B gửi PO-4711 không được liên kết vào yêu cầu của A.
- Phản hồi A1 đến muộn phải gắn vào luồng A, không ghi đè kết quả của B.

Phản hồi nên có business key/correlation reference, message reference, kết quả, mã chứng từ, trạng thái và lỗi theo hợp đồng. Không gửi thêm dữ liệu nhạy cảm không cần thiết.

## 6. Phản hồi đến muộn, lặp và sai thứ tự

Một response có thể đến sau khi bên gửi đã nhận response khác hoặc sau khi request được retry. Cần quy tắc xác định phản hồi nào là kết quả cuối.

### 6.1. Phản hồi thành công đến muộn

Trong ca chính:
- MSG-A1 tạo SO-8101 tại SAP nhưng phản hồi mất.
- MSG-A2 được gửi lại cùng nội dung và nhận lại SO-8101.
- Phản hồi A1 về muộn sau đó.

Kết quả cuối vẫn chỉ có một đơn A, một target document ID SO-8101 và lịch sử hai lượt gửi. Phản hồi muộn là bằng chứng bổ sung cho cùng kết quả, không phải yêu cầu tạo mới.

### 6.2. Quy tắc hợp nhất response

- Đối chiếu response với business key và message/correlation reference.
- Nếu response trỏ tới cùng target document ID và cùng kết quả, ghi nhận là response lặp/đến muộn.
- Nếu response mâu thuẫn trạng thái đã xác minh, không tự ghi đè; tra cứu trạng thái đích và điều tra.
- Nếu response thuộc message ID khác nhưng cùng business key, so payload fingerprint và attempt.
- Chỉ một kết quả nghiệp vụ cuối được công bố cho cùng yêu cầu tạo.
- Giữ lịch sử response để audit; không xóa response cũ.

Không dùng “response đến sau cùng” làm quy tắc mặc định. Thời điểm đến không quyết định tính đúng của trạng thái nghiệp vụ.

## 7. Xử lý đồng thời: hai lần gửi cùng lúc

Hai request giống nhau có thể đến gần như đồng thời trước khi một chứng từ được tạo. Nếu cả hai worker cùng kiểm tra “chưa có khóa” rồi cùng gọi SAP, duplicate vẫn có thể xảy ra.

### 7.1. Cơ chế kiểm soát

Có thể kết hợp:
- Unique constraint trên business key ở kho lưu idempotency.
- Atomic claim/lease để một worker giữ quyền xử lý khóa tại một thời điểm.
- Durable inbox ghi nhận request trước khi xử lý.
- Tra cứu target trước khi retry.
- Idempotency ở API đích hoặc external reference duy nhất nếu được nền tảng hỗ trợ.
- Cơ chế reconcile các request ở trạng thái PROCESSING/UNKNOWN sau khi worker dừng.

Không chỉ dùng khóa trong bộ nhớ của một instance. Khi chạy nhiều instance, request có thể tới worker khác hoặc sau khi worker khởi động lại.

### 7.2. Ca thử gửi đồng thời

Hai lần gửi của A tới gần như cùng lúc khi chưa có đơn:

1. Cả hai mang cùng business key và cùng payload fingerprint.
2. Một lượt được quyền xử lý và tạo SO-8101.
3. Lượt còn lại thấy khóa đang được xử lý, chuyển sang chờ hoặc tra cứu.
4. Sau khi đích commit, lượt còn lại liên kết tới SO-8101.
5. Kết quả cuối có một đơn, hai lượt truyền được ghi nhận.

Cần thử dừng hệ thống sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả. Khi khởi động lại, middleware phải tra cứu chứng từ đích theo khóa. Bộ nhớ khóa của riêng iFlow không chứng minh được SAP chưa ghi đơn.

## 8. Chấp nhận một phần và xử lý dòng bị từ chối

Một số giao diện hỗ trợ kết quả một phần: một số dòng được chấp nhận, dòng khác bị từ chối. Điều này chỉ hợp lệ nếu hợp đồng tích hợp và ERP cho phép bổ sung phần còn thiếu vào chứng từ đã tạo.

### 8.1. Phân biệt ba mức kết quả

- **Transport ACK:** tệp/thông điệp đã tới.
- **Business response:** từng chứng từ/dòng được chấp nhận hoặc từ chối.
- **Final business state:** trạng thái cuối sau khi xử lý phần bị từ chối hoặc bổ sung.

Không coi ACK tệp là kết quả chấp nhận dòng.

### 8.2. Nhánh EDI-12

Nhánh thử độc lập dùng PO-4712, có hai dòng giống cấu trúc PO-4711:

- Dòng 10: M1, 3 chiếc, trị giá 300.000 đồng.
- Dòng 20: M2, 5 chiếc, trị giá 400.000 đồng.

Diễn biến:
- 10:00: ACK-12 xác nhận tệp đã tới.
- 10:02: ORD-12 trả kết quả nghiệp vụ, gắn SO-8201; dòng 10 được chấp nhận, dòng 20 bị từ chối do thiếu ánh xạ M2.
- 10:10: sau khi sửa mapping, gửi bổ sung riêng dòng 20 trị giá 400.000 đồng vào SO-8201.

Kết quả cuối:
- Một đơn SO-8201.
- Dòng 10 được nhận một lần, 300.000 đồng.
- Dòng 20 được bổ sung một lần, 400.000 đồng.
- Tổng 700.000 đồng.
- Phát lại cùng mã bổ sung không tạo dòng thứ ba.

### 8.3. Điều kiện của thao tác bổ sung

Thao tác bổ sung phải có định danh riêng và liên kết với:
- Business key của đơn gốc.
- Target document ID SO-8201.
- Source line key 20.
- Phiên bản/attempt bổ sung.
- Payload fingerprint của dòng.
- Kết quả chấp nhận/từ chối.

Nếu giao diện thử không hỗ trợ bổ sung dòng vào đơn đã có, hoặc hợp đồng yêu cầu nguyên đơn được chấp nhận toàn bộ, không được tạo chứng từ một phần. Lần đầu phải bị từ chối/không tạo chứng từ theo hợp đồng, sau đó gửi lại toàn đơn khi mapping đã sửa.

Không cộng kết quả của nhánh partial vào ca chính PO-4711. Đây là một nhánh kiểm thử riêng, có trạng thái đặt lại trước khi chạy.

## 9. Tạm ngừng và xử lý kết quả chưa xác định

Không phải lúc nào có thể xác minh ngay. Hệ thống cần một trạng thái chờ có owner, thời hạn và quy tắc chuyển tiếp.

### 9.1. Quy trình chờ

Khi mất phản hồi:
1. Đánh dấu request UNKNOWN/NEEDS_RECONCILIATION.
2. Giữ business key, payload fingerprint, message ID và correlation ID.
3. Tra cứu trạng thái tại đích theo lịch retry truy vấn.
4. Lưu mỗi lần truy vấn và kết quả.
5. Nếu tìm thấy chứng từ khớp, liên kết kết quả cũ.
6. Nếu xác minh không commit, retry cùng khóa.
7. Nếu hết số lần hoặc thời gian truy vấn mà chưa rõ, đưa vào hàng đợi xác minh thủ công.
8. Bàn giao ca với owner và trạng thái; tránh người và job nền xử lý song song.

### 9.2. Nhánh thử 5, 15 và 30 giây

Tình huống mô phỏng yêu cầu truy vấn kết quả sau 5, 15 và 30 giây kể từ khi mất phản hồi. Nếu sau lần thứ ba vẫn chưa xác định:
- Chuyển vào danh sách cần xác minh.
- Giao người phụ trách.
- Giữ khóa và dữ liệu đối chiếu.
- Không tự động gửi lệnh tạo mới.
- Không để tác vụ nền và nhân viên cùng xử lý một yêu cầu.
- Ghi quyết định tiếp theo và người phê duyệt.

Thử xóa trạng thái tạm trong bộ mô phỏng để kiểm tra hệ thống có tra cứu chứng từ đích khi hết hạn lưu khóa hay không. Kết quả cần dựa trên chứng từ tại SAP, không chỉ dựa vào cache hoặc bản ghi trạng thái của middleware.

## 10. Sự kiện đến sai thứ tự và kiểm soát phiên bản

Tích hợp theo sự kiện có thể nhận phiên bản mới trước phiên bản cũ, hoặc phản hồi cập nhật đến muộn sau khi đích đã áp dụng thay đổi.

### 10.1. Phân biệt CREATE và CHANGE

Tạo đơn lần đầu và sửa đơn là hai ý định nghiệp vụ khác nhau:
- CREATE dùng business key tạo và nội dung gốc.
- CHANGE tham chiếu target document ID hoặc business key gốc, có change ID/sequence/version.
- CANCEL có quy tắc hủy riêng và kiểm tra trạng thái hiện tại.

Không dùng một request CREATE có payload khác để thay đổi chứng từ đã tạo.

### 10.2. Nhánh sự kiện v2 đến trước v1

Nhánh thử độc lập:
- Phiên bản 1 có 5 chiếc M2.
- Phiên bản 2 có 6 chiếc M2 và là bản sửa hợp lệ đã được duyệt.
- Sự kiện phiên bản 2 đến trước phiên bản 1.

Cách xử lý:
- Kiểm tra version/sequence và trạng thái gốc.
- Nếu không có chứng từ gốc, giữ sự kiện thay đổi ở trạng thái chờ hoặc yêu cầu đồng bộ trạng thái theo hợp đồng.
- Không tự tạo đơn từ CHANGE nếu hợp đồng yêu cầu CREATE trước.
- Khi trạng thái gốc đã rõ, áp dụng version được phép.
- Nếu API đã cập nhật version 2 nhưng xác nhận thông điệp bị mất, tra cứu phiên bản đích trước khi replay.
- Phát lại version 2 không tạo tác động lặp.
- Version 1 đến muộn không được làm lùi trạng thái đã áp dụng version 2.

MSG-A3 trong ca chính là yêu cầu CREATE cùng khóa nhưng payload thay đổi, nên bị conflict. Nhánh version 2 là thay đổi hợp lệ qua quy trình CHANGE đã được phê duyệt; hai tình huống không được nhập làm một.

## 11. Hai người cùng sửa một đơn: optimistic concurrency

Idempotency giải quyết gửi lặp cùng ý định; nó không tự giải quyết hai người dùng sửa cùng một chứng từ với nội dung khác nhau.

### 11.1. Kiểm soát phiên bản

Khi người dùng đọc chứng từ, hệ thống trả version/ETag. Khi ghi sửa, client gửi version đã đọc, ví dụ qua If-Match nếu API hỗ trợ. Hệ thống chỉ chấp nhận nếu version hiện tại vẫn đúng với version client đã đọc.

Nếu version đã đổi:
- Từ chối cập nhật cũ.
- Trả conflict/stale version.
- Người dùng tải trạng thái mới và quyết định sửa lại.
- Không tự ghi đè thay đổi mới bằng dữ liệu cũ.

### 11.2. Nhánh thử SUA-1 và SUA-2

Dùng bản sao SO-8101 sau MSG-A2:
- Hai người SUA-1 và SUA-2 cùng đọc V1: 3 M1, 5 M2, tổng 700.000 đồng.
- 11:01: SUA-1 ghi 6 M2 với V1; SAP lưu thành V2, tổng 780.000 đồng, nhưng phản hồi bị mất.
- 11:02: SUA-2 gửi 4 M2 với V1; hệ thống từ chối vì phiên bản cũ, giữ V2 và 780.000 đồng.
- 11:03: SUA-1 tra cứu lại; SUA-2 tải bản mới và bỏ thay đổi cũ.
- 11:04: tài khoản XEM thử sửa bằng V2; bị từ chối vì chỉ có quyền đọc.

Phải phân biệt:
- SUA-1: cập nhật đã commit nhưng phản hồi mất.
- SUA-2: xung đột phiên bản do đã đọc dữ liệu cũ.
- XEM: lỗi quyền.
Ba tình huống có nguyên nhân và cách xử lý khác nhau.

Không tự gửi lại thay đổi của SUA-2 với version mới vì điều đó có thể biến một cập nhật đã bị từ chối thành ghi đè ngoài ý muốn. Muốn tiếp tục, người dùng phải xem V2 và tạo quyết định sửa mới dựa trên trạng thái mới.

Trong kiểm thử RAP, kiểm tra trạng thái đối tượng trước và sau từng request, kể cả khi response timeout. Với dự án ứng dụng, lưu thêm response API, bằng chứng đọc lại trạng thái và cách giao diện hiển thị conflict, lỗi quyền hoặc kết quả chưa xác định.

## 12. Hóa đơn đến trước phiếu nhận trong luồng độc lập

Một hệ thống có thể gửi hóa đơn trước khi chứng từ nhận hàng được ghi nhận. Không nên tạo khoản phải trả chỉ vì đã nhận được file nếu quy tắc matching yêu cầu có phiếu nhận.

Nhánh thử riêng:
- Nhà cung cấp C gửi INV-C trước GR-C của PO-C.
- Quy tắc bài tập: chỉ xét ghi nhận khi đã nhận đủ 4 chiếc × 50.000 đồng/chiếc.
- Khi GR-C đến, kiểm tra lại đơn mua, số lượng, giá và tham chiếu.
- Gửi lặp INV-C chỉ tạo một khoản phải trả 200.000 đồng.
- Không liên kết INV-C với SO-8101; đây là luồng AP độc lập.

Cần phân biệt trạng thái nhận tệp hóa đơn, trạng thái kiểm tra/matching và trạng thái ghi nhận khoản phải trả. Nếu thiếu GR-C, hóa đơn có thể ở trạng thái chờ đối chiếu theo chính sách, không được coi là đã ghi nhận chỉ vì ACK kỹ thuật thành công.

## 13. Kiểm thử tải, thông lượng và hàng đợi

Kiểm thử tải phải đo kết quả nghiệp vụ và duplicate, không chỉ đo tốc độ nhận HTTP.

### 13.1. Kịch bản tải

Theo nhánh mô phỏng:
- Phát 1.000 yêu cầu tạo có khóa khác nhau.
- Sau đó gửi lặp 100 yêu cầu trong số đó bằng mã thông điệp mới.
- Mỗi đơn có hai dòng như mẫu: M1 3 chiếc × 100.000 và M2 5 chiếc × 80.000.
- Tổng lượt truyền: 1.100.
- Kết quả kỳ vọng: 1.000 đơn, 2.000 dòng.
- Tổng giá trị: 700 triệu đồng.
- Mục tiêu mô phỏng: P95 không quá 3 giây ở 20 lượt/giây và hàng đợi hết tồn trong 120 giây sau khi dừng gửi.

Tính toán:
\[
N_{\text{requests}}=1.000+100=1.100
\]

\[
N_{\text{orders}}=1.000
\]

\[
N_{\text{lines}}=1.000\times2=2.000
\]

\[
Value=1.000\times700.000=700.000.000\text{ VND}
\]

100 request gửi lặp phải trả lại kết quả của 100 đơn đã tồn tại, không tăng số đơn lên 1.100. Không cộng thêm 100 × 700.000 vào tổng giá trị nghiệp vụ.

### 13.2. Chỉ số cần ghi

- Throughput request/giây.
- P50, P95 và P99 từ lúc nhận tới kết quả nghiệp vụ.
- Thời gian từ SAP commit đến khi đối tác nhận business response.
- Số request tạo mới thành công.
- Số request gửi lặp được deduplicate.
- Số conflict do cùng khóa nhưng payload khác.
- Số timeout/UNKNOWN.
- Số request bị từ chối hợp lệ.
- Số lỗi kỹ thuật và lỗi nghiệp vụ.
- Độ sâu hàng đợi và thời gian drain.
- Số chứng từ/dòng thực tế ở SAP.
- Sai khác giữa message ledger và target documents.

Mục tiêu P95 ≤ 3 giây và drain ≤ 120 giây là mục tiêu của bài mô phỏng, không phải kết quả đã đạt. Chỉ được báo PASS khi có số đo thực tế và bằng chứng từ cả hai phía. Phải báo riêng lỗi và request chưa rõ kết quả; không loại chúng khỏi mẫu số để làm đẹp latency hoặc tỷ lệ thành công.

## 14. Thiết kế trạng thái và lưu vết đầu-cuối

Một luồng xử lý có thể dùng các trạng thái khái niệm:

| Trạng thái | Ý nghĩa |
|---|---|
| RECEIVED | Trung gian đã nhận request |
| VALIDATED | Schema, đối tác và khóa hợp lệ |
| CLAIMED | Worker đã nhận quyền xử lý khóa |
| SENT_TO_TARGET | Đã gửi yêu cầu tới hệ thống đích |
| TARGET_COMMITTED | Đã xác minh chứng từ được ghi nhận |
| RESPONSE_PENDING | Kết quả đích có nhưng chưa gửi/nhận được response |
| COMPLETED | Đối tác nhận business response cuối |
| REJECTED | Yêu cầu bị từ chối theo hợp đồng |
| CONFLICT | Cùng khóa nhưng nội dung hoặc version không phù hợp |
| PARTIAL | Có dòng được nhận, dòng bị từ chối theo hợp đồng partial |
| UNKNOWN | Chưa xác định được trạng thái đích |
| NEEDS_RECONCILIATION | Chờ người hoặc job đối soát |
| COMPENSATED/CANCELLED | Đã xử lý bù/hủy theo quy trình được phép |

Không phải mọi trạng thái đều cần lưu ở mọi sản phẩm. Điều quan trọng là định nghĩa chuyển trạng thái và bằng chứng tương ứng. UNKNOWN không được tự chuyển thành REJECTED chỉ vì hết timeout.

### 14.1. Correlation và lineage

Một yêu cầu cần truy vết qua:
- Partner request ID.
- Business key.
- Message ID từng lượt.
- Correlation ID.
- Middleware execution ID.
- SAP request/reference.
- Target document ID.
- Response ID.
- Retry/attempt.
- Người hoặc service account liên quan.

Nhật ký cần lưu thời điểm có timezone, trạng thái, kết quả và lỗi chuẩn hóa. Không ghi mật khẩu, token, dữ liệu cá nhân hoặc toàn bộ payload nhạy cảm nếu không cần. Có thể lưu hash và tham chiếu tới vùng dữ liệu được bảo vệ.

### 14.2. Bằng chứng theo nhóm

- **Nhóm phát triển:** hợp đồng API, schema, mã phản hồi, quy tắc idempotency, xử lý conflict, kiểm soát version và kiểm thử trạng thái ứng dụng.
- **Nhóm tích hợp:** mapping, business key, payload fingerprint, lịch sử gửi lại, correlation, response routing, bảng liên kết message tới chứng từ.
- **Nhóm vận hành:** cảnh báo, hàng đợi UNKNOWN, quyết định xử lý lại, owner, người phê duyệt, xác minh sau khôi phục và hướng dẫn bàn giao ca.

Ba nhóm phải dùng chung các định danh đủ để ghép bằng chứng, nhưng không cần chia sẻ dữ liệu nhạy cảm vượt quyền.

## 15. Xử lý sự cố và quyết định vận hành

Khi phát hiện duplicate, phản hồi sai đối tác, trạng thái không xác định hoặc lỗi cập nhật:

1. Tạm dừng retry tự động cho phạm vi khóa bị ảnh hưởng.
2. Giữ request, message, correlation và payload fingerprint.
3. Tra cứu chứng từ tại hệ thống đích.
4. Xác định có một, không có hay nhiều chứng từ.
5. Kiểm tra nội dung, đối tác, tổ chức và trạng thái.
6. Xác định side effect đã phát sinh ở hệ thống downstream chưa.
7. Chọn liên kết lại kết quả, retry cùng khóa, sửa qua CHANGE, bù trừ hoặc điều tra thủ công.
8. Ghi người quyết định, lý do, bằng chứng và thời điểm.
9. Chạy kiểm thử hồi quy và đối soát trước khi bật lại.
10. Theo dõi các request liên quan để phát hiện cùng lỗi.

Nếu có nhiều chứng từ đích cho một business key, không xóa một chứng từ theo phán đoán. Cần xác định chứng từ đúng, trạng thái downstream, giao dịch đã phát sinh và quy trình hủy/đảo được phê duyệt.

## 16. Tiêu chí chấp nhận và bộ kiểm thử

### 16.1. Tiêu chí chấp nhận

| Mã | Tiêu chí | Bằng chứng |
|---|---|---|
| AC-INT-01 | Business key phân biệt hệ thống nguồn, đối tác, tổ chức bán, thao tác và PO | Tài liệu contract và test key |
| AC-INT-02 | Message ID thay đổi theo lần truyền nhưng business key giữ nguyên khi retry | Message ledger |
| AC-INT-03 | Cùng khóa/cùng payload trả lại cùng target document ID | Test A1/A2 |
| AC-INT-04 | Cùng khóa/khác payload trả conflict, không sửa đơn | Test A3 |
| AC-INT-05 | Cùng PO nhưng đối tác khác tạo đơn độc lập | Test A và B |
| AC-INT-06 | Timeout sau commit được xử lý bằng tra cứu target | SAP document evidence và response |
| AC-INT-07 | ACK kỹ thuật không bị hiểu là business success | Test ACK-12/ORD-12 |
| AC-INT-08 | Response đến muộn/lặp không tạo chứng từ hoặc kết quả cuối thứ hai | Response history |
| AC-INT-09 | Hai request đồng thời cùng khóa không tạo duplicate | Concurrency test |
| AC-INT-10 | Kết quả partial chỉ được dùng khi contract hỗ trợ | EDI-12 line-level result |
| AC-INT-11 | UNKNOWN được giữ và giao owner sau thời gian truy vấn quy định | Pending queue và handoff |
| AC-INT-12 | Version cũ không ghi đè version mới | Optimistic concurrency test |
| AC-INT-13 | Event v2 đến trước v1 không làm lùi trạng thái | Event ordering evidence |
| AC-INT-14 | Request lặp trong tải không tăng số chứng từ | Load test và SAP count |
| AC-INT-15 | Response được gửi về đúng đối tác đã xác minh | Partner routing log |
| AC-INT-16 | Trace đầu-cuối nối được request, attempt, SAP document và response | Correlation/lineage evidence |

### 16.2. Bộ test theo tình huống

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| TC-01 | A gửi MSG-A1, SAP tạo SO-8101 nhưng response mất | Bên gửi giữ UNKNOWN; SAP có một đơn |
| TC-02 | A gửi MSG-A2 cùng nội dung | Trả SO-8101; không tạo đơn thứ hai |
| TC-03 | Response A1 đến muộn | Ghi nhận response muộn, vẫn một kết quả cuối |
| TC-04 | B gửi PO-4711 với COR-B | Tạo SO-8102 độc lập, không trả SO-8101 |
| TC-05 | A gửi MSG-A3 đổi M2 từ 5 lên 6 | Conflict; SO-8101 giữ nguyên |
| TC-06 | Hai request A cùng lúc | Một đơn được tạo; request còn lại tra cứu/liên kết |
| TC-07 | Dừng sau SAP commit trước khi middleware lưu kết quả | Khởi động lại phải tra cứu SAP, không dựa riêng iFlow memory |
| TC-08 | ACK-12 rồi ORD-12 partial | ACK chỉ xác nhận nhận tệp; ORD-12 xác nhận từng dòng |
| TC-09 | Gửi bổ sung dòng 20 vào SO-8201 | Một đơn hai dòng, tổng 700.000; replay không tạo dòng thứ ba |
| TC-10 | Sau 5/15/30 giây vẫn chưa rõ kết quả | Chuyển hàng đợi xác minh, có owner, không retry mù |
| TC-11 | Xóa trạng thái tạm trong mô phỏng | Tra cứu target document vẫn xác định được kết quả |
| TC-12 | Event v2 đến trước v1 | Không tạo sai hoặc làm lùi trạng thái; chờ/áp dụng theo version contract |
| TC-13 | SUA-1 lưu V2 nhưng mất response; SUA-2 gửi V1 | SUA-2 bị từ chối stale version; V2 giữ nguyên |
| TC-14 | XEM thử sửa | Bị từ chối quyền, dữ liệu không đổi |
| TC-15 | INV-C đến trước GR-C | Chờ matching; khi GR-C đủ 4 chiếc mới xét ghi nhận 200.000 |
| TC-16 | 1.000 request duy nhất + 100 lần gửi lại | 1.000 đơn, 2.000 dòng, 700 triệu; đo latency/drain thực tế |
| TC-17 | Callback URL không khớp hồ sơ đối tác | Không gửi kết quả tới địa chỉ chưa xác minh |
| TC-18 | Tra cứu đích bị giới hạn quyền hoặc replica trễ | Không kết luận chưa commit; chuyển UNKNOWN/reconciliation |

## 17. Bài tập thực hành: xử lý PO-4711 khi phản hồi bị mất

### Đề bài

Môi trường mô phỏng, giờ Việt Nam ngày 18/06/2026. Đối tác A gửi PO-4711 tới công ty bán VN01. Phía SAP tạo đơn bán. Khóa nghiệp vụ tạo gồm hệ thống nguồn EXT, đối tác, tổ chức bán VN01, loại thao tác CREATE và số PO. Mã thông điệp phân biệt từng lần truyền. Correlation của A là COR-A; của B là COR-B.

Nội dung đơn:
- Dòng 10: M1, 3 chiếc × 100.000 đồng.
- Dòng 20: M2, 5 chiếc × 80.000 đồng.
- Tổng 700.000 đồng, không thuế.

Diễn biến:
- 09:00:00 A gửi MSG-A1.
- 09:00:02 SAP đã lưu SO-8101 nhưng phản hồi bị mất.
- 09:00:10 A gửi MSG-A2 cùng nội dung.
- 09:00:12 phản hồi A1 về muộn.
- 09:01:00 B gửi MSG-B1, cũng dùng PO-4711 với hai dòng giống A.
- 09:02:00 A gửi MSG-A3 cùng khóa tạo nhưng đổi M2 thành 6 chiếc.

**Yêu cầu:**

1. Xác định business key, message ID, correlation ID và target document ID của từng luồng.
2. Mô tả cách xử lý A2 sau khi SAP đã tạo SO-8101.
3. Giải thích phản hồi A1 đến muộn được ghi nhận thế nào.
4. Xác định vì sao B được tạo đơn riêng dù cùng số PO.
5. Quyết định đối với A3 và nêu cách sửa đơn hợp lệ.
6. Nêu bằng chứng cần kiểm tra ở phía gửi, middleware và SAP.
7. Đề xuất trạng thái nếu sau 30 giây vẫn không xác định được SAP đã commit hay chưa.

### Tự đối chiếu

- A1 và A2 có cùng business key, cùng payload fingerprint nhưng message ID khác nhau. Correlation ID vẫn là COR-A.
- SAP đã tạo SO-8101, nên A2 phải tra cứu theo business key, xác minh đúng đối tác A, VN01 và hai dòng, sau đó trả lại SO-8101. Không tạo đơn mới.
- Response A1 đến muộn được gắn vào cùng luồng COR-A, giữ lịch sử hai lần truyền và một kết quả cuối.
- B có partner khác nên business key khác dù PO-4711 giống nhau. B được tạo SO-8102, correlation COR-B.
- A3 cùng khóa nhưng payload khác vì M2 tăng từ 5 lên 6; trả conflict, không cập nhật SO-8101. Muốn sửa phải dùng thao tác CHANGE được phê duyệt, có version.
- Kết quả sau A2: một đơn A, hai dòng, 8 chiếc, 700.000 đồng.
- Sau B1: hai đơn độc lập, tổng 16 chiếc và 1.400.000 đồng.
- A3 không làm tăng số đơn hoặc thay đổi số lượng.
- Nếu sau 30 giây vẫn chưa rõ, chuyển UNKNOWN/NEEDS_RECONCILIATION, giao owner, giữ khóa và bằng chứng; không tự gửi lệnh tạo mới.

Bằng chứng cần nối được business key, message ID, COR-A/COR-B, payload fingerprint, log middleware, SO-8101/SO-8102, trạng thái/dòng hàng ở SAP và phản hồi gửi đúng đối tác.

## 18. Bằng chứng bàn giao theo nhóm

### 18.1. Nhóm phát triển

- API/EDI contract và schema.
- Quy tắc tạo business key và payload fingerprint.
- Mã phản hồi kỹ thuật/nghiệp vụ.
- Quy tắc conflict khi cùng key khác payload.
- Kiểm soát version/ETag và quyền.
- Test trạng thái ứng dụng, lỗi và retry.
- Bằng chứng đọc lại trạng thái đích.

### 18.2. Nhóm tích hợp

- Mapping nguồn–đích và phiên bản.
- Bảng liên kết business key tới message ID, correlation và target document ID.
- Lịch sử gửi lại và response đến muộn.
- Log routing đúng đối tác.
- Bằng chứng dedup/idempotency ở nhiều instance.
- Hàng đợi UNKNOWN, partial, retry và dead-letter.
- Kết quả kiểm thử đồng thời, sai thứ tự và tải.

### 18.3. Nhóm vận hành

- Dashboard và cảnh báo request UNKNOWN.
- Quy tắc quyết định retry, chờ hoặc chuyển xác minh.
- Owner, assignee, người phê duyệt và bàn giao ca.
- Hướng dẫn tra cứu chứng từ SAP.
- Cách dừng retry khi có duplicate/conflict.
- Quy trình khôi phục, xử lý giao dịch bù và xác nhận sau khôi phục.
- Số đo latency, queue depth, drain và lỗi thực tế.

## 19. Checklist nghiệm thu kiểm chứng hai phía

1. **Business key:** khóa có đủ nguồn, đối tác, tổ chức, thao tác và số PO?
2. **Message ID:** mỗi lần truyền có ID riêng, có thể liên kết về cùng yêu cầu logic?
3. **Correlation:** các request, retry, response và target document nối được với nhau?
4. **Payload:** nội dung được chuẩn hóa đúng trước khi fingerprint/so sánh?
5. **Idempotency:** cùng key/cùng payload trả kết quả cũ; cùng key/khác payload trả conflict?
6. **Target evidence:** có tra cứu được chứng từ đích bằng nguồn tham chiếu có thẩm quyền?
7. **Unknown outcome:** timeout không bị hiểu là thất bại; có trạng thái chờ và owner?
8. **ACK semantics:** ACK kỹ thuật được phân biệt với kết quả nghiệp vụ?
9. **Late response:** response lặp/đến muộn không tạo kết quả hoặc chứng từ thứ hai?
10. **Partner routing:** kết quả trả đúng đối tác đã xác minh?
11. **Concurrency:** hai request cùng key không tạo duplicate?
12. **Partial:** chỉ chấp nhận một phần khi contract và ERP hỗ trợ rõ?
13. **Event ordering:** version cũ không làm lùi trạng thái mới?
14. **Optimistic locking:** cập nhật với version cũ bị từ chối; không ghi đè âm thầm?
15. **Permissions:** tài khoản chỉ đọc không thể sửa; lỗi quyền được phân biệt với conflict?
16. **Load:** có đo P95, throughput, queue drain, duplicate và UNKNOWN?
17. **Audit:** log đủ lineage nhưng không làm lộ secret/dữ liệu nhạy cảm?
18. **Operations:** có cảnh báo, người xử lý, hướng dẫn bàn giao và tiêu chí dừng?
19. **Evidence:** phát triển, tích hợp và vận hành nộp đủ bằng chứng theo trách nhiệm?

## Ghi nhớ

Khi hệ thống đích đã ghi nhận giao dịch nhưng phản hồi bị mất, trạng thái đúng là **chưa xác định** cho tới khi kiểm chứng được kết quả tại đích. Dùng business key ổn định để nhận diện cùng ý định nghiệp vụ, message ID để theo dõi từng lượt truyền và correlation ID để nối toàn bộ luồng. Cùng khóa/cùng nội dung phải trả lại cùng chứng từ; cùng khóa/khác nội dung phải conflict; đối tác khác phải có khóa khác. ACK kỹ thuật không chứng minh nghiệp vụ thành công. Trước khi retry, tra cứu chứng từ đích và kiểm tra cả đối tác, tổ chức, dòng hàng, số lượng, giá, trạng thái và mã chứng từ. Giữ lịch sử response đến muộn, xử lý đồng thời, partial, event ordering và version conflict theo hợp đồng. Chỉ kết thúc yêu cầu khi hai phía có bằng chứng nhất quán và kết quả được trả đúng đối tác.
