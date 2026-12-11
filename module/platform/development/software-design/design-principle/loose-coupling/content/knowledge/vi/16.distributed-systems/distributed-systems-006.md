# Thiết kế API và thông điệp có khả năng tiến hóa

Trong hệ thống phân tán, các thành phần thường được phát triển và triển khai độc lập. Một dịch vụ có thể thay đổi API, một producer có thể bổ sung trường vào event, hoặc một consumer có thể được nâng cấp chậm hơn các thành phần còn lại. Nếu thay đổi hợp đồng làm tất cả bên sử dụng phải cập nhật cùng lúc, các dịch vụ bị liên kết chặt qua thời điểm triển khai và phiên bản dữ liệu.

Thiết kế API và thông điệp có khả năng tiến hóa giúp mỗi bên thay đổi theo nhịp riêng mà vẫn cộng tác an toàn. Điều đó đòi hỏi hiểu rõ tương thích ngược và tương thích xuôi, phân biệt thay đổi cấu trúc với thay đổi ngữ nghĩa, triển khai theo giai đoạn và kiểm thử các hợp đồng mà consumer thực sự sử dụng.

Khả năng tiến hóa không có nghĩa là giữ mọi trường và mọi phiên bản mãi mãi. Mục tiêu là thay đổi có kiểm soát: biết ai bị ảnh hưởng, cung cấp thời gian chuyển đổi, theo dõi việc sử dụng hợp đồng cũ và loại bỏ nó khi không còn consumer phụ thuộc.

Sau bài học này, bạn có thể:

- Phân biệt backward compatibility, forward compatibility và breaking change.
- Đánh giá tác động của việc thêm, xóa, đổi tên hoặc thay đổi ý nghĩa trường API/message.
- Thiết kế schema có thể mở rộng với trường tùy chọn, giá trị mặc định và cách xử lý dữ liệu chưa biết.
- Triển khai thay đổi theo chiến lược expand-and-contract để tránh yêu cầu nâng cấp đồng thời.
- Chọn cách versioning, deprecation và quản lý schema phù hợp.
- Dùng consumer-driven contract test và integration test để bảo vệ khả năng tương thích.

## 1. Vì sao hợp đồng phân tán cần tiến hóa?

Giả sử `OrderService` phát event `OrderConfirmed` và `FulfillmentService` tiêu thụ event đó. Ban đầu payload có `orderId` và `total`. Sau này, nghiệp vụ cần thêm địa chỉ giao hàng đã xác nhận để kho chuẩn bị đơn.

Nếu producer và consumer luôn được triển khai cùng lúc, có thể thay đổi cả hai trong một lần phát hành. Nhưng trong hệ thống phân tán, consumer có thể chạy nhiều phiên bản, một consumer có thể ngừng hoạt động nhiều giờ, message có thể nằm trong broker hoặc được replay sau nhiều ngày. Một event mới có thể được đọc bởi consumer cũ; một consumer mới cũng có thể đọc event được lưu từ phiên bản trước.

```mermaid
flowchart LR
    P[OrderService producer] -->|OrderConfirmed v1/v2| B[Message Broker]
    B --> C1[Fulfillment v1]
    B --> C2[Analytics v3]
    B --> C3[Email v2]
```

Các thành phần không nhất thiết chạy cùng một phiên bản. Vì vậy, hợp đồng cần chịu được khoảng thời gian mà phiên bản cũ và mới cùng tồn tại.

API đồng bộ cũng gặp vấn đề tương tự. Một provider có thể được nhiều ứng dụng gọi; không thể giả định tất cả client sẽ cập nhật ngay khi provider thay đổi. Khả năng tiến hóa giúp provider bổ sung chức năng mà không phá vỡ client đang hoạt động.

## 2. Phân biệt tương thích ngược và tương thích xuôi

Hai thuật ngữ mô tả khả năng các phiên bản khác nhau cùng làm việc, nhưng hướng so sánh cần được nói rõ.

- **Backward compatibility (tương thích ngược):** phiên bản mới của provider/schema vẫn phục vụ được consumer cũ. Ví dụ, API bổ sung một trường response nhưng client cũ vẫn parse và sử dụng các trường nó biết.
- **Forward compatibility (tương thích xuôi):** consumer cũ có thể xử lý dữ liệu được tạo bởi phiên bản mới hơn. Ví dụ, consumer bỏ qua trường chưa biết trong message thay vì từ chối toàn bộ payload.
- **Breaking change (thay đổi phá vỡ tương thích):** thay đổi khiến một consumer hợp lệ trước đó không thể tiếp tục sử dụng mà không sửa đổi.

| Thay đổi | Tương thích ngược? | Tương thích xuôi? | Nhận xét |
|---|---|---|---|
| Thêm trường response tùy chọn | Thường có | Có thể, nếu consumer cũ bỏ qua trường lạ | Phụ thuộc parser và schema rule |
| Xóa trường bắt buộc | Thường không | Có thể không | Consumer mới có thể không còn dữ liệu mà nó cần từ payload cũ |
| Đổi tên trường | Thường không | Thường không | Cần giai đoạn hỗ trợ cả tên cũ và mới |
| Thêm giá trị enum | Có thể không | Có thể không | Consumer có switch exhaustive có thể lỗi với giá trị lạ |
| Đổi đơn vị từ gram sang kilogram nhưng giữ tên trường | Không an toàn | Không an toàn | Cấu trúc giữ nguyên nhưng ngữ nghĩa đã đổi |
| Thêm endpoint mới | Thường có | Thường có | Không ảnh hưởng client cũ nếu không thay endpoint cũ |

Các nhãn “thường có” không phải bảo đảm tự động. Một client JSON có thể bỏ qua trường mới, nhưng một client sinh code từ schema nghiêm ngặt có thể yêu cầu cấu trúc chính xác. Luôn đánh giá cả quy tắc schema lẫn hành vi consumer thực tế.

## 3. Thay đổi cấu trúc và thay đổi ngữ nghĩa

Một hợp đồng có hai khía cạnh:

- **Cấu trúc:** tên trường, kiểu dữ liệu, trường bắt buộc/tùy chọn, endpoint, status code, định dạng message.
- **Ngữ nghĩa:** trường biểu thị điều gì, đơn vị, thời điểm, phạm vi, quy tắc lỗi, tác dụng phụ và mức nhất quán.

Thay đổi cấu trúc dễ được phát hiện bằng schema diff. Thay đổi ngữ nghĩa có thể nguy hiểm hơn vì payload vẫn parse thành công nhưng consumer hiểu sai.

Ví dụ, response ban đầu:

```json
{
  "amount": 1250000,
  "currency": "VND"
}
```

Nếu provider đổi `amount` từ “tổng tiền trước thuế” sang “tổng tiền đã gồm thuế” mà không đổi tên hoặc mô tả, client không nhận ra thay đổi nhưng kết quả nghiệp vụ khác đi. Tương tự, trường `createdAt` có thể đổi từ thời điểm tạo đơn sang thời điểm commit database; định dạng vẫn là timestamp nhưng ý nghĩa đã thay đổi.

Hãy xem ngữ nghĩa là một phần của hợp đồng. Mô tả đơn vị, múi giờ, quy tắc làm tròn, snapshot time, trạng thái và ý nghĩa khi thiếu dữ liệu. Không tái sử dụng trường cũ cho một nghĩa mới chỉ vì kiểu dữ liệu tương thích.

## 4. Ưu tiên mở rộng hợp đồng theo cách an toàn

Các thay đổi mở rộng thường ít rủi ro hơn thay đổi phá vỡ, nếu consumer được thiết kế để chịu dữ liệu chưa biết.

Một số quy tắc hữu ích:

- Thêm trường mới dưới dạng tùy chọn nếu consumer cũ có thể tiếp tục hoạt động khi trường đó vắng mặt.
- Định nghĩa giá trị mặc định hoặc cách xử lý khi trường không được gửi.
- Giữ nguyên kiểu, đơn vị và ý nghĩa của trường hiện có.
- Consumer nên bỏ qua trường không sử dụng thay vì từ chối payload chỉ vì có trường lạ, trừ khi hợp đồng yêu cầu strict validation.
- Producer không nên bắt đầu phụ thuộc vào trường mới từ consumer cho đến khi consumer đã có khả năng cung cấp trường đó.
- Với enum hoặc loại sự kiện, consumer nên có cách xử lý giá trị chưa biết phù hợp, chẳng hạn nhánh `UNKNOWN` hoặc từ chối có kiểm soát.

Ví dụ, response có thể mở rộng từ:

```json
{
  "orderId": "ord-204",
  "status": "CONFIRMED"
}
```

sang:

```json
{
  "orderId": "ord-204",
  "status": "CONFIRMED",
  "estimatedDeliveryDate": "2026-12-15"
}
```

Client chỉ cần `orderId` và `status` vẫn hoạt động nếu nó bỏ qua trường mới. Consumer mới có thể tận dụng ngày giao dự kiến khi provider đã bắt đầu gửi trường đó.

## 5. Trường tùy chọn và giá trị mặc định cần có ngữ nghĩa rõ

Đánh dấu một trường là optional không có nghĩa là có thể tùy ý bỏ qua ý nghĩa của nó. Cần định nghĩa:

- Trường có thể vắng mặt trong trường hợp nào?
- Vắng mặt khác gì với `null`, chuỗi rỗng hoặc giá trị 0?
- Consumer nên dùng mặc định nào nếu trường không có?
- Giá trị mặc định có giữ đúng nghiệp vụ cho event/API cũ không?
- Khi trường bắt đầu được gửi, consumer có được phép thay đổi hành vi dựa trên nó không?

Ví dụ, `discountAmount` không có trong event cũ. Nếu consumer mặc định là 0, điều đó chỉ đúng nếu event cũ có nghĩa là “không có chiết khấu” hoặc hệ thống có thể tính lại một cách đáng tin cậy. Nếu trường vắng mặt có nghĩa “chưa biết”, mặc định 0 sẽ làm mất thông tin.

Không nên dùng cùng một giá trị để biểu diễn nhiều trạng thái khác nhau. Có thể cần trường trạng thái rõ ràng, `Optional`, một union type hoặc một object lồng nhau thể hiện dữ liệu đã biết/chưa biết.

## 6. Xử lý trường và enum chưa biết

Consumer thường sống lâu hơn một phiên bản schema hoặc nhận dữ liệu được tạo bởi producer mới hơn. Khả năng xử lý trường chưa biết giúp giảm coupling phiên bản.

Với JSON, nhiều parser cho phép bỏ qua property không được ánh xạ. Nhưng hành vi này cần được xác nhận trong cấu hình thực tế, đặc biệt khi dùng schema validation hoặc code generation. Với Protocol Buffers, field number và quy tắc giữ unknown fields cần được tôn trọng; không tái sử dụng field number đã xóa cho trường khác.

Enum cần chú ý hơn. Giả sử producer gửi:

```json
{ "status": "ON_HOLD" }
```

Consumer chỉ biết `NEW`, `CONFIRMED`, `CANCELLED` có thể ném lỗi khi deserialize hoặc đi vào nhánh không được xử lý. Các lựa chọn:

- Có giá trị fallback `UNKNOWN` và xử lý an toàn.
- Giữ giá trị enum thô dưới dạng string nếu cần lưu hoặc chuyển tiếp giá trị chưa biết.
- Từ chối có kiểm soát và đưa message vào dead-letter/review queue nếu không thể tiếp tục an toàn.
- Định nghĩa rõ consumer nào phải hiểu mọi giá trị và consumer nào có thể bỏ qua.

Không nên biến mọi trạng thái lạ thành `CONFIRMED` hoặc một trạng thái mặc định có tác dụng nghiệp vụ. Fallback phải an toàn và không làm sai dữ liệu.

## 7. Chiến lược expand-and-contract

Khi cần đổi tên hoặc thay cấu trúc một trường, không nên xóa trường cũ trong cùng lần triển khai với việc thêm trường mới. Có thể dùng chiến lược **expand-and-contract** (mở rộng rồi thu hẹp) để các phiên bản cùng tồn tại trong thời gian chuyển đổi.

Ví dụ đổi `customerName` thành `displayName`:

```mermaid
flowchart TD
    A[1. Expand: producer hỗ trợ cả tên cũ và mới] --> B[2. Consumer cập nhật để đọc tên mới, fallback tên cũ]
    B --> C[3. Producer bắt đầu phát tên mới và vẫn giữ tên cũ]
    C --> D[4. Theo dõi consumer cũ, xác nhận không còn đọc tên cũ]
    D --> E[5. Contract: ngừng phát tên cũ trong giai đoạn đã thông báo]
    E --> F[6. Dọn code fallback và tài liệu cũ]
```

Trình tự cụ thể có thể khác tùy quyền sở hữu và cách triển khai. Một quy trình an toàn thường gồm:

1. Mở rộng provider/schema để hỗ trợ cả biểu diễn cũ và mới.
2. Cập nhật consumer để đọc trường mới và có fallback cho dữ liệu cũ.
3. Triển khai consumer trước khi producer bắt đầu chỉ gửi trường mới.
4. Chuyển producer sang ghi/phát trường mới; có thể phát cả hai trường trong giai đoạn chuyển tiếp.
5. Theo dõi log, metric và contract test để xác nhận consumer đã di chuyển.
6. Thông báo deprecation và chỉ xóa trường cũ khi không còn consumer hợp lệ phụ thuộc.

Với database, cùng ý tưởng có thể áp dụng qua add column, dual write/read, backfill, chuyển consumer rồi drop column. Cần tránh dual write không nhất quán; nếu ghi hai trường, chúng phải được cập nhật nguyên tử hoặc có quy tắc đối soát rõ.

## 8. Versioning API và message

Versioning hữu ích khi thay đổi không thể giữ tương thích. Nhưng tăng version không thay thế việc thiết kế hợp đồng tốt.

Các cách thường gặp:

| Cách versioning | Ví dụ | Phù hợp khi |
|---|---|---|
| URL version | `/v1/orders`, `/v2/orders` | API công khai cần duy trì nhiều contract rõ ràng |
| Header/media type | `Accept: application/vnd.example.v2+json` | Muốn giữ URL ổn định và thương lượng representation |
| Schema version trong message | `schemaVersion: 2` | Consumer cần biết cách diễn giải payload hoặc replay dữ liệu cũ |
| Event type version | `OrderConfirmed.v2` | Ngữ nghĩa hoặc cấu trúc event thay đổi không tương thích |
| Không version tường minh | Chỉ mở rộng tương thích | Thay đổi nhỏ có thể tiến hóa an toàn theo quy tắc chung |

Không cần tạo version mới cho mọi trường được thêm. Quá nhiều version làm tăng chi phí triển khai, tài liệu, kiểm thử và hỗ trợ. Chỉ version khi có thay đổi không tương thích hoặc khi các contract khác nhau cần tồn tại độc lập.

Nếu tạo API v2, cần có kế hoạch cho v1: thời hạn hỗ trợ, metric sử dụng, thông báo deprecation, hướng dẫn migration và điều kiện kết thúc. Không nên duy trì vô thời hạn mọi phiên bản nếu không có consumer hoặc lý do vận hành.

## 9. Thông điệp sự kiện có vòng đời dài hơn một lần triển khai

Message có thể nằm trong broker, retry queue, dead-letter queue, archive hoặc kho event để replay. Do đó, schema cũ có thể được đọc nhiều tháng sau khi producer đã nâng cấp.

Thiết kế event cần lưu ý:

- Event mô tả một sự kiện đã xảy ra, nên tránh thay đổi ngược ý nghĩa của payload đã phát.
- Trường mới nên được thêm theo cách consumer cũ có thể chịu được.
- Consumer cần xử lý event cũ vẫn còn trong queue hoặc archive.
- Nếu cần đổi ngữ nghĩa, tạo event type/version mới thay vì diễn giải lại event cũ.
- Có thể dùng upcaster/adapter để chuyển schema cũ sang mô hình nội bộ hiện tại khi replay.
- Giữ metadata như `eventId`, `eventType`, `schemaVersion`, `occurredAt`, aggregate ID và version khi cần cho thứ tự, deduplication và trace.

Ví dụ, `OrderConfirmed` v1 chỉ có `orderId` và `total`; v2 thêm `shippingAddressSnapshot`. Consumer có thể hỗ trợ cả hai: v2 lấy địa chỉ từ payload; v1 có thể truy vấn API cũ hoặc đánh dấu cần bổ sung dữ liệu theo quy trình migration. Cần xác định rõ hành vi cho v1; không giả định mọi event cũ sẽ biến mất ngay sau deploy.

## 10. Consumer-driven contract testing

Provider có thể nghĩ rằng một thay đổi tương thích, nhưng consumer thực tế có thể dựa vào chi tiết chưa được ghi rõ. Consumer-driven contract testing giúp ghi nhận những phần contract mà consumer đang sử dụng.

Quy trình thường gồm:

1. Consumer mô tả request/response hoặc event fields mà nó cần.
2. Contract được lưu và chia sẻ với provider.
3. Provider chạy verification để xác nhận implementation vẫn đáp ứng các kỳ vọng đó.
4. CI kiểm tra contract khi provider hoặc consumer thay đổi.
5. Các contract cũ được cập nhật hoặc loại bỏ khi consumer không còn dùng.

Contract test nên tập trung vào ngữ nghĩa và hành vi cần thiết, không khóa mọi trường response hoặc chi tiết triển khai. Nếu consumer chỉ dùng `orderId` và `status`, contract không nên thất bại chỉ vì provider thêm `internalProcessingCode` mà consumer bỏ qua.

Với message, có thể kiểm tra schema compatibility trong registry, xác minh consumer parse được payload mới và chạy test replay với mẫu message cũ. Schema validation là một phần của kiểm thử, không thay thế kiểm thử hành vi nghiệp vụ.

## 11. Schema registry và quy tắc tương thích

Khi nhiều producer/consumer chia sẻ message schema, schema registry có thể lưu phiên bản schema và áp dụng quy tắc tương thích khi đăng ký thay đổi.

Các chế độ thường gặp gồm:

- **Backward:** schema mới có thể đọc dữ liệu được ghi theo schema cũ.
- **Forward:** schema cũ có thể đọc dữ liệu được ghi theo schema mới.
- **Full:** cả hai hướng đều được hỗ trợ.
- **Transitive:** kiểm tra tương thích với nhiều phiên bản trước đó, không chỉ phiên bản ngay liền kề.

Tên và chi tiết chế độ phụ thuộc công cụ registry/serialization. Cần xác minh cấu hình thực tế, đặc biệt với Avro, Protobuf, JSON Schema và quy tắc default/optional. Một schema pass compatibility check vẫn có thể thay đổi ngữ nghĩa hoặc gây lỗi ở consumer code nếu enum, nullability hay parser được xử lý khác.

## 12. Thay đổi có thể phá vỡ tương thích

Các thay đổi sau thường cần kế hoạch migration hoặc version mới:

- Xóa hoặc đổi tên trường mà consumer đang sử dụng.
- Đổi kiểu dữ liệu theo cách không thể chuyển đổi an toàn, ví dụ string sang object với cấu trúc khác.
- Chuyển trường tùy chọn thành bắt buộc mà producer cũ không gửi.
- Thay đổi đơn vị, múi giờ, quy tắc làm tròn hoặc ý nghĩa của trường.
- Đổi status code hoặc ý nghĩa lỗi mà client dùng để điều khiển luồng.
- Thay đổi thứ tự, tính nguyên tử, idempotency hoặc thời điểm phát event.
- Thêm giá trị enum khiến consumer exhaustive không xử lý được.
- Siết validation khiến request hợp lệ trước đây bị từ chối.

Trước khi triển khai, hãy xác định consumer nào bị ảnh hưởng, có thể hỗ trợ song song không, thời gian migration, rollback strategy và cách quan sát việc sử dụng phiên bản cũ.

## 13. Deprecation và loại bỏ contract cũ

Deprecation là thông báo rằng một endpoint, trường hoặc message version sẽ không còn được hỗ trợ sau một mốc hoặc điều kiện xác định. Nó cần đi kèm kế hoạch thực tế:

- Nêu rõ thành phần bị deprecate và phương án thay thế.
- Công bố thời điểm hoặc thời hạn hỗ trợ.
- Cung cấp hướng dẫn migration và ví dụ.
- Theo dõi consumer/version vẫn sử dụng contract cũ.
- Trao đổi với owner của consumer còn hoạt động.
- Chỉ loại bỏ khi đã đáp ứng tiêu chí kết thúc hỗ trợ.
- Có phương án rollback nếu việc loại bỏ làm phát sinh lỗi ngoài dự kiến.

Với HTTP API, có thể dùng header deprecation/sunset nếu nền tảng hỗ trợ, tài liệu và dashboard usage. Với event, cần lưu ý message cũ có thể được replay sau thời điểm producer ngừng phát schema cũ. Consumer có thể cần giữ parser/upcaster lâu hơn thời gian phát event cũ.

Không nên chỉ xóa code cũ vì “đã deploy phiên bản mới”. Cần bằng chứng rằng không còn consumer hợp lệ phụ thuộc vào nó.

## 14. Tương thích trong triển khai nhiều phiên bản

Trong một đợt rollout, có thể tồn tại producer cũ và mới cùng lúc, consumer cũ và mới cùng lúc. Cần kiểm tra các tổ hợp có thể xuất hiện.

| Producer | Consumer | Câu hỏi cần xác minh |
|---|---|---|
| Cũ | Cũ | Hành vi hiện tại vẫn hoạt động |
| Mới | Cũ | Consumer cũ có chịu được payload mới không? |
| Cũ | Mới | Consumer mới có đọc được payload cũ không? |
| Mới | Mới | Hai bên có thống nhất contract và semantics mới không? |

Nếu hệ thống có message lưu lâu, còn cần kiểm tra consumer mới với event cũ từ archive. Nếu có rollback, consumer mới có phải tiếp tục hoạt động với producer cũ sau khi rollback không?

Triển khai canary hoặc rolling deployment có thể giảm rủi ro, nhưng chỉ khi các phiên bản cùng tồn tại tương thích. Nếu một thay đổi phá vỡ contract, cần version song song hoặc migration có điều phối thay vì rollout dần trên cùng một contract không tương thích.

## 15. Ví dụ: đổi `customerName` thành `displayName`

Giả sử API ban đầu trả:

```json
{
  "customerId": "cus-18",
  "customerName": "Nguyen An"
}
```

Tên trường `customerName` cần đổi thành `displayName` vì nó là tên hiển thị, không nhất thiết là tên pháp lý. Nếu đổi ngay, client cũ sẽ không đọc được tên nữa.

Một migration theo giai đoạn:

**Giai đoạn 1 — Provider mở rộng response:**

```json
{
  "customerId": "cus-18",
  "customerName": "Nguyen An",
  "displayName": "Nguyen An"
}
```

**Giai đoạn 2 — Consumer chuyển sang đọc trường mới và fallback:**

```java
String name = response.displayName() != null
    ? response.displayName()
    : response.customerName();
```

**Giai đoạn 3 — Provider ngừng phát trường cũ sau khi theo dõi usage:**

```json
{
  "customerId": "cus-18",
  "displayName": "Nguyen An"
}
```

**Giai đoạn 4 — Consumer xóa fallback và provider xóa code tương thích cũ.**

Nếu event cũ vẫn được lưu hoặc replay, consumer có thể phải giữ khả năng đọc `customerName` trong upcaster hoặc adapter lịch sử lâu hơn API response thông thường.

## 16. Quy trình đánh giá một thay đổi hợp đồng

Trước khi sửa API hoặc message schema, hãy đi qua các bước:

1. **Xác định owner và consumer.** Ai công bố contract, ai đang sử dụng và ai chịu trách nhiệm migration?
2. **Mô tả thay đổi cấu trúc.** Trường/endpoint nào được thêm, xóa, đổi tên, đổi kiểu hoặc đổi tính bắt buộc?
3. **Mô tả thay đổi ngữ nghĩa.** Đơn vị, thời điểm, trạng thái, lỗi và tác dụng phụ có thay đổi không?
4. **Đánh giá hai hướng tương thích.** Consumer cũ đọc dữ liệu mới được không? Consumer mới đọc dữ liệu cũ được không?
5. **Kiểm tra parser và schema rule.** Unknown fields, enum, null, default và generated client hoạt động thế nào?
6. **Chọn chiến lược rollout.** Có thể expand-and-contract hay cần version song song?
7. **Viết contract test.** Kiểm tra provider và consumer với cả payload cũ lẫn mới.
8. **Triển khai và quan sát.** Theo dõi lỗi parse, tỷ lệ dùng trường/version cũ, consumer lag và retry.
9. **Deprecate có điều kiện.** Chỉ xóa contract cũ khi có bằng chứng không còn consumer cần nó.
10. **Cập nhật tài liệu và ví dụ.** Ghi rõ schema, semantics, migration và thời hạn hỗ trợ.

## 17. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Xem mọi thay đổi thêm trường là an toàn | Parser strict hoặc consumer code có thể lỗi | Kiểm tra hành vi parser và contract test thực tế |
| Đổi ý nghĩa trường mà không đổi tên | Consumer parse được nhưng xử lý sai nghiệp vụ | Giữ semantics cũ hoặc tạo trường/event version mới |
| Xóa trường ngay khi producer đã deploy | Consumer cũ hoặc event replay bị lỗi | Expand-and-contract và theo dõi usage |
| Dùng version mới cho mọi thay đổi nhỏ | Tăng số contract phải hỗ trợ | Ưu tiên thay đổi tương thích và version khi cần |
| Chỉ kiểm tra schema, không kiểm tra hành vi | Schema hợp lệ nhưng logic consumer sai | Thêm consumer/provider contract và integration test |
| Giả định consumer cập nhật đồng thời | Rolling deployment tạo tổ hợp phiên bản không tương thích | Thiết kế để old/new cùng tồn tại trong thời gian migration |
| Phát toàn bộ entity vào event | Lộ dữ liệu và coupling vào mô hình nội bộ | Thiết kế payload theo ngữ nghĩa event và nhu cầu consumer |

## 18. Kiểm thử và quan sát khả năng tiến hóa

Một bộ kiểm thử phù hợp có thể gồm:

| Loại kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| Schema compatibility check | Phát hiện thay đổi schema không tương thích | CI kiểm tra schema mới với các phiên bản được hỗ trợ |
| Consumer contract test | Xác nhận provider giữ những trường/ngữ nghĩa consumer cần | Client cũ vẫn đọc response sau khi thêm trường mới |
| Provider verification | Xác nhận implementation đáp ứng contract đã công bố | Provider trả đúng status, kiểu và semantics |
| Cross-version test | Kiểm tra payload cũ/mới với consumer mới/cũ | Replay event v1 bằng consumer hiện tại |
| Migration integration test | Xác minh expand-and-contract | Hai trường cũ/mới cùng hoạt động trong giai đoạn chuyển tiếp |
| Deprecation test/monitor | Xác nhận không còn consumer dùng contract cũ | Dashboard không còn request tới endpoint v1 |

Trong production, theo dõi:

- Request/message theo phiên bản schema và client version.
- Lỗi deserialize, validation, unknown enum và contract violation.
- Tỷ lệ consumer dùng trường cũ hoặc endpoint cũ.
- Consumer lag, dead-letter và lỗi replay.
- Tỷ lệ response lỗi sau mỗi đợt rollout.
- Thời gian từ thông báo deprecation đến khi consumer cuối cùng di chuyển.

Số liệu sử dụng giúp quyết định khi nào có thể loại bỏ contract cũ. Nếu không có telemetry, đội phát triển phải dựa vào giả định rằng không còn consumer nào, rất dễ bỏ sót tích hợp ít được sử dụng.

## Ghi nhớ

API và message cần tiến hóa trong khi nhiều phiên bản producer/consumer cùng tồn tại. Hãy phân biệt tương thích ngược, tương thích xuôi và breaking change; đánh giá cả cấu trúc lẫn ngữ nghĩa. Ưu tiên bổ sung trường tùy chọn có ý nghĩa rõ, xử lý trường/enum chưa biết an toàn và không tái sử dụng tên trường cho nghĩa mới. Với thay đổi phá vỡ, dùng expand-and-contract, versioning và deprecation có theo dõi thay vì yêu cầu mọi thành phần triển khai cùng lúc. Contract test, schema compatibility check, replay test và telemetry giúp xác minh thay đổi thực sự an toàn. Khả năng tiến hóa tốt giữ hợp đồng ổn định cho consumer, cho phép provider cải tiến độc lập và loại bỏ phần cũ khi đã có bằng chứng không còn người sử dụng.
