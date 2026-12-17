# Interface chậm, thông điệp trùng hoặc hệ thống ngoài ngừng hoạt động

## 1. Mục tiêu và bối cảnh triển khai ERP

Trong dịch vụ **ERP_IMPLEMENTATION**, ERP thường trao đổi với đối tác, WMS, CRM, ngân hàng, hệ thống hóa đơn, cổng thương mại điện tử và các nền tảng bên ngoài. Các luồng này có thể chạy đồng bộ qua API hoặc bất đồng bộ qua message broker, webhook, EDI và file. Khi interface chậm, phản hồi bị mất hoặc hệ thống ngoài ngừng hoạt động, một giao dịch có thể đã được ghi nhận ở đích dù bên gửi chưa nhận được kết quả.

Đây là tình huống nguy hiểm hơn một lỗi kết nối thông thường. Nếu người gửi coi timeout là thất bại và gửi lại bằng một yêu cầu tạo mới, ERP có thể tạo đơn hàng, hóa đơn, bút toán hoặc lệnh thanh toán trùng. Nếu hệ thống tự động bỏ qua thông điệp trùng quá rộng, nó có thể làm mất một yêu cầu hợp lệ có nội dung đã thay đổi. Nếu xử lý thủ công trong lúc job nền vẫn retry, hai bên có thể cùng tạo một giao dịch.

Kiểm thử liên phòng ban phải chứng minh toàn bộ chuỗi xử lý:

- Đối tác gửi yêu cầu và nhận biên nhận kỹ thuật.
- Middleware nhận, xác thực, định tuyến, lưu dấu vết và gửi sang ERP.
- ERP ghi nhận giao dịch hoặc trả lỗi nghiệp vụ.
- Middleware/ERP trả kết quả nghiệp vụ về đúng đối tác.
- Bộ phận nghiệp vụ, vận hành và hỗ trợ xác minh trạng thái khi phản hồi chậm hoặc không rõ.
- Khi hệ thống phục hồi, thông điệp được xử lý lại có kiểm soát, không mất, không trùng và không làm lùi trạng thái.

Sau bài này, người học có thể thiết kế test cho timeout, duplicate, replay, outage, queue backlog, phản hồi muộn, cập nhật đồng thời, đối soát và bàn giao sự cố giữa các nhóm.

## 2. Phân biệt biên nhận kỹ thuật và kết quả nghiệp vụ

Một trong những nguyên nhân gây duplicate là coi mọi phản hồi thành công đều có cùng ý nghĩa.

| Phản hồi | Ý nghĩa | Điều chưa được chứng minh |
|---|---|---|
| HTTP 200/202 hoặc transport ACK | Yêu cầu/tệp đã được nhận ở một tầng giao tiếp. | ERP đã tạo chứng từ và nghiệp vụ đã hoàn tất. |
| Middleware ACK | Middleware đã nhận hoặc lưu thông điệp theo thiết kế. | Hệ thống đích đã commit giao dịch. |
| Business response | Hệ thống nghiệp vụ trả trạng thái chấp nhận/từ chối và tham chiếu chứng từ. | Các bước sau như giao hàng, xuất hóa đơn hoặc thanh toán đã hoàn tất. |
| Reconciliation result | Đã đối chiếu trạng thái, chứng từ và dữ liệu giữa các bên. | Không thay thế phê duyệt nghiệp vụ cho thay đổi tiếp theo. |

**Nguyên tắc:** timeout hoặc mất phản hồi không chứng minh giao dịch thất bại. Khi không xác định được trạng thái ở đích, phải giữ yêu cầu ở trạng thái chờ xác minh và tra cứu bằng khóa nghiệp vụ. Không tự tạo một yêu cầu mới với khóa khác để “thử lại”.

### 2.1. Các mốc cần ghi nhận

Với mỗi lần truyền, cần phân biệt:

1. Thời điểm đối tác phát yêu cầu.
2. Thời điểm middleware nhận và xác nhận.
3. Thời điểm ERP nhận yêu cầu.
4. Thời điểm ERP commit chứng từ.
5. Thời điểm ERP phát phản hồi.
6. Thời điểm middleware nhận phản hồi.
7. Thời điểm đối tác nhận kết quả nghiệp vụ.

Các mốc này giúp xác định timeout xảy ra trước hay sau khi ERP ghi nhận dữ liệu.

## 3. Khóa nghiệp vụ, mã thông điệp và nội dung yêu cầu

### 3.1. Ba loại định danh khác nhau

| Định danh | Mục đích | Có dùng để chống tạo trùng nghiệp vụ một mình không? |
|---|---|---|
| Business/idempotency key | Nhận diện cùng một yêu cầu nghiệp vụ qua nhiều lần truyền. | Có, theo hợp đồng và phạm vi duy nhất đã xác định. |
| Message/attempt ID | Phân biệt từng lần truyền, phục vụ log và điều tra. | Không. Lần gửi lại thường có message ID mới. |
| Correlation ID | Liên kết log, request, response và các hệ thống trong một luồng. | Không. Dùng để truy vết. |

Một yêu cầu được gửi lại có thể có message ID mới nhưng vẫn phải giữ nguyên business key. Nếu dùng message ID làm khóa chống trùng, mỗi lần retry sẽ bị coi là một nghiệp vụ mới.

### 3.2. Thành phần khóa nghiệp vụ

Khóa phải đủ phân biệt hai yêu cầu độc lập nhưng ổn định qua các lần truyền lại. Tùy hợp đồng tích hợp, có thể gồm:

- Hệ thống nguồn.
- Đối tác/tenant gửi.
- Pháp nhân hoặc tổ chức bán/nhận nghiệp vụ.
- Loại thao tác, ví dụ CREATE hay CHANGE.
- Số tham chiếu đơn hàng phía đối tác.

Không dùng riêng số PO, message ID hoặc tổng tiền làm khóa. Hai đối tác khác nhau có thể cùng dùng PO-4711; một đối tác có thể gửi nhiều message ID cho cùng PO; hai đơn khác nhau cũng có thể có tổng tiền bằng nhau.

### 3.3. So sánh nội dung đã chuẩn hóa

Sau khi tìm thấy khóa nghiệp vụ, cần so nội dung yêu cầu:

- Mã hàng và số dòng.
- Số lượng, đơn vị tính và quy tắc quy đổi.
- Thứ tự dòng sau khi chuẩn hóa.
- Đơn vị/đối tượng nhận hàng hoặc khách hàng.
- Các trường nghiệp vụ bắt buộc khác theo contract.

Không so chuỗi thô nếu hợp đồng cho phép khác biệt về thứ tự dòng hoặc định dạng. Ngược lại, không bỏ qua trường có ý nghĩa nghiệp vụ. Có thể lưu payload fingerprint của nội dung đã chuẩn hóa để phân biệt:

- Cùng khóa, cùng nội dung: replay/idempotent request.
- Cùng khóa, khác nội dung: conflict hoặc yêu cầu thay đổi theo quy trình riêng.
- Khác khóa: yêu cầu nghiệp vụ độc lập nếu các điều kiện khác hợp lệ.

Không tự động cập nhật đơn cũ chỉ vì một thông điệp CREATE cùng khóa có payload khác.

## 4. Idempotency và xử lý thông điệp trùng

### 4.1. Idempotency là gì?

Một thao tác idempotent có thể được gửi lại nhiều lần với cùng định danh nghiệp vụ mà không tạo thêm tác động nghiệp vụ. Với thao tác tạo đơn, nhiều lần truyền cùng business key và cùng nội dung phải dẫn đến một đơn duy nhất.

Kết quả gửi lại nên trả về cùng tham chiếu chứng từ đã tạo hoặc trạng thái đang xử lý, thay vì tạo chứng từ mới.

### 4.2. Luồng xử lý khuyến nghị

~~~text
Receive message
      |
      v
Validate identity and business key
      |
      v
Lookup key at durable destination
      |
      +---- No existing result ----> Create transaction once
      |                                  |
      |                                  v
      |                             Persist key + document
      |
      +---- Same key, same content --> Return existing result
      |
      +---- Same key, changed content -> Conflict / change workflow
      |
      +---- State cannot be verified -> Pending reconciliation
~~~

Tra cứu và ghi nhận khóa phải đủ bền vững để sống qua restart, retry và hết hạn cache. Nếu chỉ lưu khóa trong bộ nhớ của middleware/iFlow, việc mất trạng thái tạm không chứng minh ERP chưa ghi chứng từ.

### 4.3. Ranh giới transaction

Nên thiết kế để việc tạo chứng từ và lưu dấu vết idempotency được liên kết an toàn. Nếu không thể commit nguyên tử giữa middleware và ERP, cần có cơ chế tra cứu ở đích, inbox/outbox hoặc quy trình reconciliation. Khi kết quả chưa rõ, không được suy luận dựa trên việc khóa tạm còn hay mất.

### 4.4. Phân biệt duplicate với thay đổi hợp lệ

Một yêu cầu CREATE lặp cùng nội dung được trả lại kết quả cũ. Một yêu cầu cùng khóa nhưng thay đổi số lượng, giá hoặc mặt hàng phải được xử lý theo contract:

- Từ chối conflict nếu CREATE không cho phép sửa.
- Yêu cầu thao tác CHANGE có thẩm quyền và phiên bản phù hợp.
- Không âm thầm ghi đè chứng từ đã tạo.

## 5. Trạng thái xử lý khi interface chậm hoặc mất phản hồi

Nên quản lý trạng thái đủ rõ để đối tác và vận hành biết việc gì đang xảy ra:

| Trạng thái khái niệm | Ý nghĩa | Hành động tiếp theo |
|---|---|---|
| Received | Đã nhận thông điệp ở tầng giao tiếp. | Xác nhận biên nhận theo contract. |
| In progress | Đang xử lý ở middleware/ERP. | Theo dõi timeout và trạng thái xử lý. |
| Created/Committed | Chứng từ đã được ghi nhận ở đích. | Trả business response và tham chiếu chứng từ. |
| Response pending | Đích đã xử lý nhưng phản hồi chưa tới bên gửi. | Tra cứu kết quả theo business key; không tạo mới. |
| Unknown/Pending reconciliation | Chưa xác định chắc trạng thái tại đích. | Giữ chờ, giao owner và đối soát. |
| Rejected | Bị từ chối theo validation/contract/business rule. | Trả lỗi rõ; chỉ sửa và gửi lại theo quy trình. |
| Conflict | Cùng khóa nhưng nội dung/phiên bản không tương thích. | Không ghi đè; chuyển sang change workflow. |
| Completed | Kết quả nghiệp vụ đã được xác nhận ở các bên liên quan. | Đóng luồng và lưu bằng chứng. |

Không gộp “Received” với “Created”. Không chuyển “Unknown” thành “Failed” chỉ vì hết thời gian chờ.

## 6. Phối hợp liên phòng ban và phân định trách nhiệm

| Nhóm | Trách nhiệm khi interface chậm/trùng/gián đoạn |
|---|---|
| Đối tác/khách hàng gửi | Giữ business key, message ID và correlation ID; retry đúng hợp đồng; không tự đổi khóa để né duplicate. |
| Nhóm tích hợp/middleware | Xác thực, mapping, routing, idempotency coordination, retry, queue và log hai chiều. |
| Nhóm ERP chức năng | Xác minh chứng từ đích, trạng thái nghiệp vụ, rule CREATE/CHANGE và xử lý conflict. |
| Nhóm phát triển/API | Đảm bảo contract, concurrency control, idempotency và response semantics. |
| SAP/ERP Operations | Theo dõi job, queue, log, trạng thái dịch vụ, khôi phục và kiểm soát replay. |
| Bộ phận nghiệp vụ | Xác nhận đơn đúng, xử lý thay đổi có thẩm quyền và quyết định ngoại lệ. |
| Service desk/incident manager | Tiếp nhận, phân loại, giao owner, cập nhật tình trạng và điều phối khôi phục. |

Không để nhân viên nghiệp vụ và job nền cùng xử lý một yêu cầu chưa rõ trạng thái. Incident owner phải chỉ định một luồng xử lý, ghi người đang giữ việc và xác nhận trước khi mở retry/replay.

## 7. Chuẩn bị môi trường, dữ liệu và bằng chứng

### 7.1. Điều kiện trước test

- Dùng môi trường mô phỏng/test, không tạo giao dịch thật ngoài kế hoạch.
- Xác nhận endpoint, tenant, đối tác và tổ chức bán/nhận.
- Chuẩn bị khóa nghiệp vụ, message ID riêng cho từng lần gửi và correlation ID.
- Đồng bộ thời gian và timezone giữa đối tác, middleware và ERP.
- Chuẩn bị cách tạo timeout/mất phản hồi có kiểm soát.
- Có quyền tra cứu chứng từ đích và trạng thái message.
- Chuẩn bị log middleware, API response, ERP document log và queue metrics.
- Đặt lại trạng thái trước mỗi nhánh thử độc lập.

### 7.2. Bằng chứng tối thiểu

Mỗi lần gửi cần ghi:

- Business key và payload fingerprint đã chuẩn hóa.
- Message ID, correlation ID và đối tác.
- Timestamp ở từng tầng.
- Endpoint/environment và phiên bản mapping/contract.
- Kết quả transport ACK và business response riêng biệt.
- ERP document number, document status và số dòng.
- Retry count, queue status, lỗi và người xử lý.
- Kết quả reconciliation và quyết định cuối.

Log phải tránh ghi dữ liệu nhạy cảm không cần thiết. Có thể lưu hash/fingerprint và các trường tham chiếu thay vì toàn bộ payload nếu chính sách bảo mật yêu cầu.

## 8. Ca chính thực hành PO-4711: đối tác gửi lại sau khi mất phản hồi

### 8.1. Dữ kiện

Tình huống mô phỏng diễn ra trong giờ Việt Nam ngày 18/06/2026. Đối tác A gửi đơn mua tới công ty bán VN01; phía SAP ghi nhận kết quả là đơn bán. Khóa yêu cầu gồm hệ thống nguồn EXT, đối tác, tổ chức bán VN01, loại thao tác tạo và số PO.

| Dòng | Mặt hàng | Số lượng | Đơn giá | Thành tiền |
|---|---|---:|---:|---:|
| 10 | M1 | 3 chiếc | 100.000 VND | 300.000 VND |
| 20 | M2 | 5 chiếc | 80.000 VND | 400.000 VND |
| **Tổng** |  | **8 chiếc** |  | **700.000 VND** |

Không tính thuế. So nội dung sau khi chuẩn hóa số lượng, đơn vị và thứ tự dòng. Không dùng riêng PO, message ID hoặc tổng tiền làm khóa. A mua cho A-01; B mua cho B-01. Ca chính chấp nhận nguyên đơn. Đường trả kết quả phải khớp hồ sơ đối tác đã xác minh.

Kiểm tra số học của ca chính: dòng 10 là 3 × 100.000 = 300.000 VND; dòng 20 là 5 × 80.000 = 400.000 VND; tổng là 700.000 VND và tổng số lượng là 8 chiếc.

### 8.2. Diễn biến

| Giờ | Lần gửi/sự kiện | Kết quả và bằng chứng cần xác nhận |
|---|---|---|
| 09:00:00 | A gửi MSG-A1 cho PO-4711. | Ghi nhận business key, payload và correlation COR-A. |
| 09:00:02 | SAP lưu SO-8101 rồi mất phản hồi. | ERP có đúng một đơn; bên gửi timeout và chưa biết kết quả. |
| 09:00:10 | A gửi MSG-A2 cùng nội dung. | Tra cứu khóa tại đích, liên kết lại SO-8101 và trả đúng số đơn cho A. |
| 09:00:12 | Phản hồi của A1 về muộn. | Giữ một kết quả cuối, lưu lịch sử hai lần truyền; không tạo thêm đơn. |
| 09:01:00 | B gửi MSG-B1 cũng dùng PO-4711 với cùng hai dòng. | Tạo SO-8102 cho B; theo dõi bằng COR-B; B không nhận số đơn của A. |
| 09:02:00 | A gửi MSG-A3 cùng khóa CREATE nhưng đổi M2 thành 6 chiếc. | Trả conflict theo hợp đồng; không tăng số đơn hoặc sửa SO-8101. Muốn sửa phải dùng quy trình CHANGE có thẩm quyền. |

### 8.3. Kết quả cần đạt

- Sau A2, A có đúng một đơn SO-8101, hai dòng, 8 chiếc và 700.000 VND.
- Sau B1, có hai đơn độc lập: SO-8101 của A và SO-8102 của B; tổng 16 chiếc và 1.400.000 VND.
- A3 không làm tăng số đơn và không thay đổi số lượng M2 của SO-8101.
- Phản hồi muộn A1 không tạo kết quả thứ hai hoặc làm sai trạng thái cuối.
- Mỗi đối tác chỉ nhận số đơn thuộc hồ sơ của mình.
- Nếu không kiểm chứng được trạng thái tại đích, giữ yêu cầu chờ đối chiếu, không mặc định đã thất bại.

### 8.4. Đề bài kiểm thử

1. Xác định business key của A và B; giải thích vì sao cùng PO-4711 không làm hai đơn bị gộp.
2. Lập timeline giữa message ID, correlation ID, thời điểm SAP commit và thời điểm đối tác nhận business response.
3. Chứng minh A2 là replay cùng nội dung và được liên kết về SO-8101.
4. Chứng minh A3 là cùng khóa nhưng khác nội dung, phải conflict chứ không phải replay hợp lệ.
5. Đối soát số đơn, số dòng, số lượng và giá trị sau từng mốc.
6. Nêu hành động khi ERP đã commit nhưng không thể xác minh phản hồi.

## 9. Nhánh thử độc lập: gửi đồng thời và tranh chấp tạo đơn

Đặt lại trạng thái trước nhánh này; không cộng kết quả vào ca chính PO-4711.

Hai lần gửi của A cùng business key và nội dung đến gần như đồng thời khi chưa có đơn. Tạo tranh chấp có kiểm soát:

1. Cả hai request cùng tra cứu và chưa thấy chứng từ.
2. Chỉ một lượt được quyền tạo/commit đơn.
3. Lượt còn lại phải chờ, nhận kết quả hiện có hoặc truy vấn lại theo contract.
4. Sau cùng chỉ có một đơn và một bộ dòng.

Thử dừng xử lý sau khi SAP ghi thành công nhưng trước khi middleware lưu kết quả. Khi khởi động lại, tra cứu chứng từ đích theo business key. Bộ nhớ khóa riêng của iFlow không chứng minh được SAP chưa ghi đơn.

Kiểm tra cơ chế chống race condition ở nơi có thẩm quyền tạo chứng từ: unique constraint, lock có kiểm soát, atomic check-and-create hoặc cơ chế tương đương. Một bước “lookup rồi create” tách rời mà không có kiểm soát đồng thời vẫn có thể tạo hai đơn.

## 10. Nhánh thử độc lập: chấp nhận một phần

Đặt lại trạng thái và dùng PO-4712, không cộng với ca PO-4711. Chỉ chạy nhánh này nếu giao diện thử và hợp đồng tích hợp hỗ trợ bổ sung dòng vào đơn đã có. Nếu contract yêu cầu nguyên đơn, lần gửi đầu không được tạo chứng từ khi một dòng không hợp lệ.

| Giờ | Sự kiện | Kết quả mong đợi |
|---|---|---|
| 10:00 | Tệp EDI-12 có hai dòng như PO-4711; nhận ACK-12. | ACK chỉ xác nhận tệp đã tới. |
| 10:02 | Phản hồi ORD-12 gắn SO-8201. | Dòng 10 được nhận, trị giá 300.000; dòng 20 bị từ chối do thiếu mapping M2. |
| 10:10 | Sửa mapping và gửi bù riêng dòng 20, trị giá 400.000, dưới thao tác bổ sung. | Dòng 20 được thêm vào SO-8201. |
| Sau đó | Phát lại cùng mã bổ sung. | Không tạo dòng thứ ba. |

Kết quả cuối của nhánh là một đơn có hai dòng, tổng 700.000 VND. Phản hồi ORD-12 phải nêu số đơn, dòng được nhận và lỗi dòng bị từ chối. Nếu contract yêu cầu nguyên đơn, kết quả lần đầu là từ chối toàn bộ và không tạo SO-8201; không áp dụng cách chấp nhận từng dòng.

Đối soát giá trị của nhánh: 300.000 + 400.000 = 700.000 VND. Lượt gửi bổ sung chỉ mang dòng 20 trị giá 400.000 VND, không gửi lại dòng 10 đã được nhận.

## 11. Nhánh thử độc lập: tạm ngừng và trạng thái chưa rõ

Đặt lại trạng thái trước nhánh này. Mục tiêu là kiểm tra quy trình khi đã mất phản hồi nhưng chưa thể xác định chứng từ có được tạo hay không.

- Truy vấn kết quả sau 5, 15 và 30 giây tính từ lúc mất phản hồi.
- Nếu sau lần thứ ba vẫn chưa xác định được, chuyển vào danh sách cần xác minh, gắn khóa nghiệp vụ và người phụ trách.
- Không để tác vụ nền và nhân viên cùng xử lý một yêu cầu.
- Khi đã có bằng chứng ở ERP, trả kết quả hiện có; nếu chưa có, chỉ retry theo hợp đồng sau khi xác minh.
- Trong môi trường mô phỏng, thử xóa trạng thái tạm của middleware để kiểm tra khả năng tra cứu chứng từ đích khi khóa tạm hết hạn.

Không xóa trạng thái idempotency hoặc dấu vết audit trong production để “thử lại”. Mục đích của phép thử là chứng minh trạng thái bền vững và khả năng đối soát khi cache hoặc bộ nhớ tạm không còn.

## 12. Nhánh thử độc lập: sự kiện đến sai thứ tự

Đặt lại trạng thái trước nhánh này và tách khỏi MSG-A3.

Một bản sửa hợp lệ phiên bản 2, đổi M2 thành 6 chiếc, đến trước bản tạo phiên bản 1 với M2 là 5 chiếc. Phiên bản 2 phải được duyệt theo quy trình sửa đơn, không phải thông điệp CREATE thay đổi nội dung.

Kiểm thử:

1. Khi phiên bản 2 đến trước, hệ thống đọc trạng thái gốc hoặc giữ chờ theo hợp đồng.
2. Không tự áp dụng thay đổi nếu chưa có đơn gốc hoặc chưa đủ phê duyệt.
3. Thử dừng sau khi API mô phỏng đã cập nhật nhưng trước khi xác nhận thông điệp.
4. Phát lại phiên bản 2 không tạo tác động lần hai.
5. Khi phiên bản 1 đến muộn, không được làm lùi trạng thái hoặc ghi đè phiên bản 2.
6. Audit phải ghi version, người duyệt, thứ tự nhận và thứ tự áp dụng.

## 13. Nhánh thử độc lập: tải và duplicate ở quy mô lớn

Đặt lại trạng thái và dùng bộ khóa riêng cho bài tải; không cộng kết quả vào ca chính.

**Dữ kiện tải mô phỏng:**

- Phát 1.000 yêu cầu tạo với 1.000 business key khác nhau.
- Sau đó gửi lặp 100 yêu cầu trong số đó bằng message ID mới nhưng giữ nguyên business key và nội dung.
- Mỗi đơn có hai dòng mẫu: M1 3 chiếc × 100.000 VND và M2 5 chiếc × 80.000 VND.
- Mục tiêu là 20 lượt gửi/giây.
- Phân vị 95 của thời gian từ lúc nhận đến kết quả nghiệp vụ không quá 3 giây.
- Hàng đợi phải hết tồn trong 120 giây sau khi dừng gửi.

**Kết quả kỳ vọng để đối chiếu:**

| Chỉ tiêu | Giá trị |
|---|---:|
| Tổng lượt gửi | 1.100 |
| Business key khác nhau | 1.000 |
| Đơn được tạo | 1.000 |
| Dòng đơn | 2.000 |
| Giá trị mỗi đơn | 700.000 VND |
| Tổng giá trị | 700.000.000 VND |

Đây là ngưỡng và kết quả kỳ vọng của bài mô phỏng, không phải số đo đã chạy. Báo cáo thực tế phải ghi throughput, p50/p95/p99, queue depth, retry, duplicate được nhận diện, lỗi và yêu cầu chưa rõ kết quả. Không ghi đạt mục tiêu nếu chưa có số đo.

## 14. Nhánh thử độc lập: hóa đơn mua vào đến trước phiếu nhận

Đặt lại trạng thái và dùng luồng mua vào riêng. Không liên kết hóa đơn này với SO-8101 hoặc PO-4711.

Nhà cung cấp C gửi INV-C trước phiếu nhận GR-C. Theo quy tắc bài tập, hệ thống chờ nhận đủ 4 chiếc, đơn giá 50.000 VND/chiếc, rồi mới xét ghi nhận.

Giá trị cần ghi nhận sau khi đủ điều kiện là 4 × 50.000 = 200.000 VND.

1. INV-C đến trước GR-C: đưa vào trạng thái chờ đối chiếu; chưa tạo khoản phải trả.
2. GR-C đến: kiểm tra đơn mua, số lượng, giá và tham chiếu.
3. Khi đủ điều kiện, ghi nhận khoản phải trả 200.000 VND.
4. Gửi lặp INV-C: liên kết kết quả hiện có, chỉ có một khoản phải trả.

Kiểm thử này xác nhận interface chậm hoặc thứ tự chứng từ không làm ERP ghi nhận công nợ trước khi đủ điều kiện.

## 15. Nhánh thử độc lập: hai người sửa cùng một đơn

Đặt lại bản sao SO-8101 sau MSG-A2. Nhánh này tách khỏi yêu cầu tạo A3. Theo hợp đồng thử, SUA-1 và SUA-2 được phép sửa đơn của A; XEM chỉ được đọc. Mỗi lần sửa phải gửi phiên bản đã đọc, ví dụ ETag/If-Match nếu giao diện hỗ trợ. V1 và V2 là ký hiệu phiên bản trả về trong bài thử.

| Lúc | Thao tác | Trạng thái tại đích |
|---|---|---|
| 11:00 | Hai người cùng đọc V1. | 3 M1, 5 M2, tổng 700.000 VND. |
| 11:01 | SUA-1 ghi 6 M2 với V1; mạng mất phản hồi sau khi lưu. | V2: 3 M1, 6 M2, tổng 780.000 VND. |
| 11:02 | SUA-2 gửi 4 M2 với V1. | Từ chối phiên bản cũ; giữ V2 và 780.000 VND. |
| 11:03 | SUA-1 tra cứu lại; SUA-2 tải bản mới và bỏ thay đổi cũ. | Một đơn, một lần sửa thành công. |
| 11:04 | XEM thử sửa bằng V2 hợp lệ. | Từ chối vì thiếu quyền; dữ liệu giữ nguyên. |

Kiểm tra giá trị sau cập nhật: 3 × 100.000 + 6 × 80.000 = 780.000 VND. Đây là giá trị của nhánh sửa đồng thời, không phải kết quả của ca chính hoặc A3.

Đối chiếu lịch sử theo người sửa, khóa đơn và phiên bản trước/sau. Không tự gửi lại thay đổi của SUA-2 bằng phiên bản mới. Phải phân biệt lỗi quyền, xung đột phiên bản và phản hồi bị mất. Kiểm tra trạng thái đối tượng trước/sau mỗi yêu cầu, phản hồi API, bằng chứng đọc lại và cách giao diện hiển thị thông báo.

## 16. Bộ test case liên phòng ban

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| CFT-01 | A gửi MSG-A1 với PO-4711 hợp lệ. | Lưu business key, COR-A và nội dung đã chuẩn hóa. |
| CFT-02 | SAP commit SO-8101 nhưng phản hồi bị mất. | Bên gửi timeout; đích có một đơn, trạng thái bên gửi là chưa rõ. |
| CFT-03 | A gửi MSG-A2 cùng key và payload. | Trả lại SO-8101; không tạo đơn thứ hai. |
| CFT-04 | Phản hồi A1 về muộn sau A2. | Một kết quả cuối, hai lần truyền được lưu lịch sử. |
| CFT-05 | B gửi MSG-B1 cùng PO-4711 nhưng partner B. | Tạo SO-8102 độc lập; không lẫn số đơn giữa A và B. |
| CFT-06 | A gửi A3 cùng CREATE key nhưng M2 đổi từ 5 thành 6. | Conflict; không sửa SO-8101 hoặc tăng số đơn. |
| CFT-07 | Không tra được trạng thái tại đích sau timeout. | Pending reconciliation; không mặc định thất bại và không tạo key mới. |
| CFT-08 | Hai request cùng key đến đồng thời. | Chỉ một lần tạo; request còn lại nhận kết quả hiện có/chờ truy vấn. |
| CFT-09 | Middleware restart sau khi SAP commit nhưng trước khi lưu kết quả tạm. | Tra cứu đích và khôi phục kết quả; không tạo trùng. |
| CFT-10 | Phản hồi trùng hoặc đến sai thứ tự. | Không làm lùi trạng thái hoặc tạo side effect lần hai. |
| CFT-11 | Hệ thống ngoài ngừng hoạt động. | Queue giữ thông điệp, alert được phát và retry theo policy. |
| CFT-12 | Hệ thống ngoài phục hồi. | Replay có kiểm soát, queue giảm, reconciliation đạt. |
| CFT-13 | Khóa tạm hết hạn trong môi trường mô phỏng. | Vẫn tra được chứng từ đích; không suy luận từ cache. |
| CFT-14 | PO-4712 được chấp nhận từng dòng theo contract. | ORD-12 phản ánh dòng 10 nhận, dòng 20 lỗi; bổ sung riêng không tạo dòng trùng. |
| CFT-15 | Contract PO-4712 yêu cầu nguyên đơn nhưng một dòng lỗi. | Từ chối toàn đơn; không tạo chứng từ một phần. |
| CFT-16 | Chạy tải 1.000 key và 100 lượt gửi lặp. | Kỳ vọng 1.000 đơn, 2.000 dòng, 700 triệu VND; đo SLA thực tế. |
| CFT-17 | INV-C đến trước GR-C. | Chờ nhận đủ hàng; không ghi công nợ sớm. |
| CFT-18 | Gửi lặp INV-C sau khi đã ghi nhận. | Một khoản phải trả 200.000 VND. |
| CFT-19 | SUA-1 update V1 thành V2 nhưng mất phản hồi. | Tra cứu thấy V2; không ghi lại thay đổi lần hai. |
| CFT-20 | SUA-2 gửi update bằng V1 đã cũ. | Từ chối version conflict; giữ dữ liệu V2. |
| CFT-21 | XEM gửi update dù chỉ có quyền đọc. | Từ chối authorization; không thay đổi dữ liệu. |

Mỗi test case phải ghi nhánh được reset, precondition, business key, message ID, correlation ID, payload, expected/actual, trạng thái ERP, log và người xác nhận. Không gộp kết quả các nhánh độc lập thành một tổng số liệu.

## 17. Theo dõi, xử lý sự cố và khôi phục dịch vụ

### 17.1. Chỉ số vận hành

- Số message nhận, xử lý, thành công, lỗi và đang chờ.
- Queue depth, oldest message age và tốc độ drain.
- Request timeout, response latency và p95/p99.
- Số lần retry theo interface/đối tác.
- Số duplicate được nhận diện và số conflict.
- Số yêu cầu trạng thái chưa rõ/Pending reconciliation.
- Thời gian từ khi dịch vụ phục hồi đến khi backlog về mức bình thường.
- Số giao dịch bị mất, trùng hoặc cần điều chỉnh sau reconciliation.

### 17.2. Runbook khi hệ thống ngoài ngừng hoạt động

1. Xác nhận phạm vi outage và interface bị ảnh hưởng.
2. Tạm dừng hoặc giới hạn retry nếu có nguy cơ quá tải.
3. Giữ message trong queue hoặc vùng lưu bền vững theo thiết kế.
4. Phân loại thông điệp đã nhận, đang xử lý, đã commit và chưa rõ trạng thái.
5. Thông báo đối tác và owner nghiệp vụ theo incident procedure.
6. Khi dịch vụ phục hồi, kiểm tra health và contract trước khi mở replay.
7. Replay theo business key, sequence và idempotency policy.
8. Đối chiếu số message, chứng từ, dòng và giá trị hai phía.
9. Xử lý exception còn lại, xác nhận không mất/trùng.
10. Đóng incident khi owner nghiệp vụ và operations xác nhận.

### 17.3. Không xử lý thủ công song song với retry nền

Khi chuyển một yêu cầu sang xử lý thủ công, phải pause hoặc loại trừ đúng message khỏi job tự động theo runbook. Ghi rõ người giữ việc và trạng thái. Sau khi xử lý, cập nhật kết quả để job nền không tiếp tục tạo lại giao dịch.

## 18. Bằng chứng, tiêu chí nghiệm thu và checklist

### 18.1. Bằng chứng cần bàn giao

| Nhóm | Bằng chứng |
|---|---|
| Phát triển/API | API contract, response semantics, idempotency behavior, version/concurrency test. |
| Tích hợp | Mapping, message history, retry/replay history, business key tới chứng từ ERP. |
| ERP chức năng | Chứng từ đích, trạng thái, số dòng, số lượng, giá trị và kết quả xử lý conflict. |
| Vận hành | Alert, queue metrics, outage/recovery runbook, quyết định replay, người phê duyệt và xác nhận sau khôi phục. |
| Nghiệp vụ | Xác nhận đơn đúng, thay đổi được duyệt, không tạo đơn/công nợ trùng. |

### 18.2. Tiêu chí nghiệm thu

- Timeout sau commit không dẫn tới tạo chứng từ thứ hai.
- Cùng business key và cùng payload trả về cùng kết quả nghiệp vụ.
- Cùng key nhưng payload khác được xử lý theo conflict/change workflow.
- Khác đối tác hoặc khác phạm vi nghiệp vụ tạo yêu cầu độc lập đúng hợp đồng.
- Phản hồi muộn, duplicate callback và message sai thứ tự không làm lặp hoặc lùi trạng thái.
- Khi không rõ trạng thái, yêu cầu được giữ chờ và có owner đối soát.
- Outage không làm mất message; recovery không tạo giao dịch trùng.
- Partial acceptance chỉ chạy khi contract cho phép; kết quả từng dòng rõ ràng.
- Retry/replay có idempotency, correlation và reconciliation.
- Các nhánh độc lập được reset và báo cáo riêng.
- Không còn defect nghiêm trọng chưa có quyết định; evidence và sign-off đầy đủ.

### 18.3. Checklist

**Khóa và thông điệp**

- [ ] Business key phân biệt đúng nguồn, đối tác, tổ chức, thao tác và tham chiếu nghiệp vụ.
- [ ] Message ID phân biệt từng lần gửi; correlation ID nối được log hai đầu.
- [ ] Payload được chuẩn hóa trước khi so sánh.
- [ ] Cùng key/cùng nội dung được xử lý idempotent; cùng key/khác nội dung không bị ghi đè.

**Timeout, duplicate và outage**

- [ ] Mất phản hồi sau commit không bị coi là thất bại.
- [ ] Tra cứu trạng thái tại ERP trước khi retry tạo mới.
- [ ] Race condition chỉ cho một lần tạo chứng từ.
- [ ] Queue, retry, replay, callback muộn và event ordering được kiểm tra.
- [ ] Khi trạng thái chưa rõ có pending owner và reconciliation path.
- [ ] Sau outage, backlog được xử lý và đối soát.

**Liên phòng ban và nghiệm thu**

- [ ] Đối tác, tích hợp, ERP, nghiệp vụ và operations có trách nhiệm rõ.
- [ ] Chứng từ, dòng, số lượng, giá trị và trạng thái khớp.
- [ ] Các nhánh test độc lập không cộng dồn kết quả.
- [ ] Log, metric, incident, runbook và sign-off được lưu.

**Kết quả cần đạt:** kiểm thử liên phòng ban phải chứng minh một yêu cầu nghiệp vụ chỉ tạo ra tác động đúng một lần dù interface chậm, phản hồi mất, thông điệp trùng hoặc hệ thống ngoài ngừng hoạt động. Khi trạng thái chưa rõ, hệ thống phải giữ yêu cầu để đối soát; khi phục hồi, việc gửi lại phải liên kết về kết quả đã có hoặc đi qua quy trình thay đổi được phê duyệt. Chỉ khi dữ liệu, chứng từ, trách nhiệm và bằng chứng khớp giữa đối tác, middleware, ERP và vận hành, luồng tích hợp mới đủ điều kiện nghiệm thu.
