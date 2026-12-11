# Liên kết phát hành khi thay đổi buộc nhiều dịch vụ triển khai cùng lúc

## Mục tiêu

Trong hệ thống phân tán, các dịch vụ có thể được triển khai thành những đơn vị riêng. Tuy nhiên, việc có nhiều tiến trình, container hoặc repository không tự động tạo ra khả năng phát hành độc lập. Nếu một thay đổi ở dịch vụ A chỉ hoạt động khi dịch vụ B được cập nhật cùng lúc, hai dịch vụ vẫn có **liên kết phát hành (release coupling)**.

Liên kết phát hành xuất hiện khi một thành phần không thể triển khai hoặc đưa thay đổi vào sử dụng an toàn nếu không phối hợp phiên bản, schema, cấu hình hoặc thời điểm phát hành với thành phần khác. Ví dụ, dịch vụ Đơn hàng đổi tên trường trong API, trong khi dịch vụ Báo cáo chỉ hiểu tên cũ. Nếu không có giai đoạn tương thích, hai dịch vụ phải được triển khai đồng thời hoặc phải có một đợt phát hành phối hợp.

Thiết kế liên kết lỏng hướng đến việc giữ hợp đồng cộng tác rõ ràng và giảm tác động dây chuyền khi thay đổi triển khai. Vì vậy, cần nhận diện lúc nào nhiều dịch vụ đang bị buộc vào cùng một nhịp phát hành, tìm nguyên nhân của sự phụ thuộc và chọn cách tạo tương thích theo từng bước.

Bài học này tập trung vào **liên kết phát hành**, phân biệt nó với liên kết lúc chạy, nhận diện nguyên nhân thường gặp và áp dụng các kỹ thuật như thay đổi tương thích ngược, expand-contract, versioning, contract testing và tách thời điểm triển khai khỏi thời điểm kích hoạt tính năng.

Sau bài học, bạn có thể:

- Giải thích liên kết phát hành và phân biệt nó với liên kết lúc chạy.
- Nhận diện dấu hiệu nhiều dịch vụ phải triển khai cùng lúc.
- Tìm nguyên nhân trong API, schema dữ liệu, thư viện dùng chung, cấu hình và hợp đồng sự kiện.
- Thiết kế thay đổi tương thích để producer và consumer có thể nâng cấp ở các thời điểm khác nhau.
- Sử dụng expand-contract, versioning và contract testing để giảm phối hợp phát hành.
- Xác định khi nào cần giữ một đợt phát hành phối hợp vì bất biến nghiệp vụ hoặc giới hạn kỹ thuật thực sự.
- Đo lường mức độ độc lập phát hành bằng bằng chứng vận hành.

## 1. Liên kết phát hành là gì?

Một dịch vụ có thể có pipeline build, kiểm thử và triển khai riêng nhưng vẫn không thể phát hành độc lập. Nếu pipeline của dịch vụ này phải chờ dịch vụ khác deploy xong mới được phép chạy production, hoặc cả hai phải được đưa lên production trong một cửa sổ ngắn, chúng có liên kết phát hành.

Ví dụ:

1. Dịch vụ Đơn hàng đổi trường `customerName` thành `buyerName` trong response.
2. Dịch vụ Báo cáo vẫn đọc `customerName`.
3. Khi chỉ triển khai phiên bản mới của Đơn hàng, Báo cáo lỗi.
4. Đội ngũ phải triển khai hai dịch vụ cùng một đợt hoặc trì hoãn thay đổi.

Vấn đề không nằm ở việc hai dịch vụ có giao tiếp hay không. Giao tiếp là điều bình thường. Vấn đề nằm ở việc **một thay đổi nội bộ của bên cung cấp buộc bên sử dụng phải thay đổi và triển khai cùng thời điểm**.

~~~mermaid
flowchart LR
    A[Order service v2] -->|buyerName only| B[Reporting service v1]
    B --> X[Runtime failure]
    A -. must coordinate release .-> B
~~~

Nếu bên cung cấp có thể duy trì hợp đồng cũ trong giai đoạn chuyển tiếp, Báo cáo có thể tiếp tục hoạt động trong khi được nâng cấp sau đó. Khi đó, việc triển khai hai dịch vụ không còn bị khóa vào cùng một thời điểm.

## 2. Phân biệt triển khai, phát hành và kích hoạt tính năng

Các thuật ngữ này thường bị dùng thay thế cho nhau, nhưng chúng mô tả các bước khác nhau:

- **Build:** tạo artifact từ mã nguồn và phụ thuộc.
- **Deploy:** đưa một artifact hoặc cấu hình đến môi trường.
- **Release:** cho phép phiên bản hoặc hành vi mới phục vụ người dùng hay consumer.
- **Activate:** bật một tính năng hoặc đường xử lý cụ thể, có thể qua feature flag hoặc cấu hình.

Một dịch vụ có thể được deploy trước nhưng chưa activate tính năng mới. Điều này cho phép triển khai theo từng bước và kiểm tra readiness trước khi mở rộng sử dụng.

Ví dụ, dịch vụ Đơn hàng có thể được triển khai với khả năng trả cả `customerName` và `buyerName`. Tính năng đọc `buyerName` ở consumer được bật sau khi các consumer đã hỗ trợ. Khi mọi consumer đã chuyển đổi, trường cũ mới được gỡ bỏ.

Tách các bước này giúp giảm yêu cầu phát hành đồng thời. Tuy nhiên, feature flag không sửa được hợp đồng không tương thích nếu code mới vẫn phá vỡ consumer cũ ngay khi deploy. Artifact cần có khả năng cùng tồn tại trước khi tính năng được bật.

## 3. Liên kết phát hành khác liên kết lúc chạy như thế nào?

**Liên kết lúc chạy (runtime coupling)** mô tả sự phụ thuộc khi hệ thống đang thực thi: một dịch vụ gọi API của dịch vụ khác, chờ response hoặc cần dịch vụ đó sẵn sàng để hoàn thành thao tác.

**Liên kết phát hành (release coupling)** mô tả sự phụ thuộc khi thay đổi và triển khai: một dịch vụ chỉ có thể phát hành an toàn khi dịch vụ khác được cập nhật hoặc phối hợp cùng thời điểm.

Hai loại có thể xuất hiện độc lập:

| Tình huống | Runtime coupling | Release coupling |
|---|---|---|
| A gọi API ổn định của B, B giữ tương thích nhiều phiên bản | Có | Thấp |
| A và B không gọi nhau lúc chạy nhưng dùng chung thư viện nội bộ phải nâng cấp đồng bộ | Không nhất thiết | Có |
| A gửi event qua broker, B xử lý event theo schema tương thích | Có quan hệ dữ liệu bất đồng bộ | Thấp nếu schema được quản lý tốt |
| A và B cùng sửa một bảng dùng chung, thay đổi schema phá vỡ code còn lại | Có thể có | Cao |
| A gọi B đồng bộ và mỗi thay đổi API đều buộc deploy cả hai | Có | Cao |

Mục tiêu không phải loại bỏ mọi runtime interaction. Một dịch vụ có thể phụ thuộc vào khả năng của dịch vụ khác nhưng vẫn được triển khai độc lập nếu hợp đồng có tương thích và có chính sách xử lý lỗi rõ ràng.

Ngược lại, hai dịch vụ không gọi trực tiếp nhau vẫn có thể liên kết phát hành thông qua schema chung, thư viện dùng chung hoặc cấu hình được quản lý đồng bộ.

## 4. Dấu hiệu nhiều dịch vụ đang bị khóa vào cùng một đợt phát hành

Hãy tìm các dấu hiệu trong lịch sử thay đổi, pipeline và quy trình triển khai:

- Một PR thay đổi API phải chứa code sửa ở nhiều repository.
- Pipeline của dịch vụ A chờ dịch vụ B deploy xong mới được phép chạy production.
- Đội ngũ duy trì một release train cố định vì các dịch vụ không tương thích phiên bản lệch nhau.
- Một thay đổi schema buộc tất cả consumer phải dừng hoặc deploy cùng lúc.
- Shared library thay đổi một kiểu dữ liệu khiến nhiều dịch vụ phải build lại ngay lập tức.
- Rollback một dịch vụ làm dịch vụ khác không thể hoạt động.
- Các nhóm phải lập lịch phối hợp mỗi lần thay đổi trường API hoặc event.
- Một dịch vụ thường xuyên trì hoãn phát hành vì consumer chưa sẵn sàng nâng cấp.
- CI chỉ kiểm tra cặp phiên bản mới nhất mà không kiểm tra khả năng cùng tồn tại với phiên bản đang chạy.

Không phải mọi đợt triển khai phối hợp đều là lỗi. Một thay đổi lớn có thể cần đồng bộ vì bất biến nghiệp vụ hoặc giới hạn chuyển đổi dữ liệu. Điều cần điều tra là việc phối hợp có trở thành yêu cầu mặc định cho các thay đổi thông thường hay không.

Có thể theo dõi một số chỉ số:

- Tỷ lệ release cần phối hợp từ hai dịch vụ trở lên.
- Số lần deploy bị chặn bởi consumer chưa tương thích.
- Thời gian từ lúc producer sẵn sàng đến khi consumer có thể nâng cấp.
- Số lần rollback nhiều dịch vụ cùng lúc.
- Số thay đổi API/schema có breaking change.
- Thời gian duy trì phiên bản tương thích song song.

Các chỉ số này giúp xác định xu hướng. Không nên dùng riêng số lượng microservice hoặc số lần deploy làm thước đo độc lập phát hành.

## 5. Nguyên nhân thường gặp: hợp đồng API thay đổi phá vỡ consumer

Một API có thể trở thành nguồn release coupling khi producer thay đổi cấu trúc hoặc ngữ nghĩa mà không duy trì tương thích.

Ví dụ API ban đầu:

~~~json
{
  "orderId": "O-1042",
  "customerName": "An",
  "total": 250000
}
~~~

Consumer đang đọc `customerName`. Producer muốn đổi tên thành `buyerName`:

~~~json
{
  "orderId": "O-1042",
  "buyerName": "An",
  "total": 250000
}
~~~

Nếu producer bỏ trường cũ ngay trong cùng một release, consumer cũ bị lỗi. Có thể giảm liên kết phát hành bằng quy trình chuyển tiếp:

1. Producer thêm `buyerName` nhưng vẫn giữ `customerName`.
2. Deploy producer phiên bản tương thích với cả consumer cũ và mới.
3. Consumer chuyển sang đọc `buyerName`.
4. Xác nhận không còn consumer nào sử dụng trường cũ.
5. Producer loại bỏ `customerName` trong một thay đổi breaking được quản lý riêng.

Trong giai đoạn chuyển tiếp, producer cần xác định một nguồn dữ liệu chuẩn cho cả hai trường để tránh giá trị mâu thuẫn. Nếu trường mới có ngữ nghĩa khác, không được chỉ sao chép giá trị cũ mà không định nghĩa quy tắc.

### 5.1. Tương thích ngược và tương thích xuôi

- **Tương thích ngược (backward compatibility):** phiên bản mới của producer vẫn phục vụ consumer cũ.
- **Tương thích xuôi (forward compatibility):** consumer có thể xử lý hợp đồng có bổ sung hoặc thay đổi được cho phép mà không lỗi.
- **Tương thích giữa các phiên bản cùng tồn tại:** producer và consumer ở các phiên bản khác nhau vẫn cộng tác an toàn trong giai đoạn rollout.

Không phải mọi định dạng hoặc giao thức tự động có các bảo đảm này. Ví dụ, JSON consumer thường bỏ qua trường chưa biết nếu được thiết kế như vậy, nhưng có thể lỗi nếu trường bắt buộc bị thiếu hoặc kiểu dữ liệu thay đổi.

Hãy xác định rõ ai là producer, ai là consumer, phiên bản nào đang chạy và kiểu thay đổi nào được phép. Đừng chỉ ghi chung “API backward compatible” mà không nêu phạm vi.

## 6. Dùng chiến lược Expand-Contract cho thay đổi schema

Expand-contract là cách thay đổi hợp đồng hoặc schema qua nhiều giai đoạn để phiên bản cũ và mới có thể cùng tồn tại.

~~~mermaid
flowchart TD
    A[1. Expand: thêm cấu trúc mới] --> B[2. Migrate: consumer chuyển sang cấu trúc mới]
    B --> C[3. Observe: xác nhận không còn dùng cấu trúc cũ]
    C --> D[4. Contract: loại bỏ cấu trúc cũ]
~~~

Ví dụ đổi cột `customer_name` thành `buyer_name` trong cơ sở dữ liệu:

**Giai đoạn 1 — Expand**

- Thêm cột `buyer_name`.
- Code mới ghi cả cột cũ và cột mới trong thời gian chuyển tiếp, hoặc có cơ chế đồng bộ có kiểm soát.
- Code đọc hỗ trợ dữ liệu từ cột mới và fallback theo quy tắc được định nghĩa.

**Giai đoạn 2 — Migrate**

- Backfill dữ liệu lịch sử sang `buyer_name`.
- Deploy các consumer đọc cột mới.
- Theo dõi truy vấn và lỗi để biết consumer nào còn dùng cột cũ.

**Giai đoạn 3 — Observe**

- Xác nhận mọi consumer đã chuyển.
- Kiểm tra báo cáo, batch job, dashboard, script và tác vụ vận hành.
- Dừng ghi cột cũ khi không còn consumer phụ thuộc.

**Giai đoạn 4 — Contract**

- Xóa cột cũ và code tương thích.
- Gỡ cơ chế đồng bộ chuyển tiếp.
- Cập nhật tài liệu schema và contract test.

Không nên xóa cột cũ ngay khi code mới đã deploy. Có thể còn batch job hoặc phiên bản consumer cũ đang chạy. Giai đoạn observe cần dựa trên telemetry và inventory consumer, không chỉ giả định từ danh sách repository.

### 6.1. Tránh dual-write không nhất quán

Ghi hai nơi hoặc hai cột có thể tạo ra trạng thái lệch nếu một thao tác thành công còn thao tác kia thất bại. Cần xác định một trong các cách:

- Ghi cả hai trong cùng một transaction nếu cùng database.
- Dùng một nguồn chuẩn và đồng bộ bản sao theo cơ chế có thể retry.
- Dùng trigger hoặc migration có thời hạn nếu tổ chức hiểu rõ tác dụng phụ.
- Có kiểm tra đối soát và cảnh báo khi hai giá trị khác nhau.

Expand-contract là chiến lược rollout, không phải lý do để duy trì hai mô hình dữ liệu mãi mãi.

## 7. Tránh chia sẻ cơ sở dữ liệu như hợp đồng giữa dịch vụ

Nếu nhiều dịch vụ đọc và ghi trực tiếp cùng một schema, một thay đổi bảng có thể buộc tất cả dịch vụ triển khai đồng thời. Điều này tạo liên kết dữ liệu và liên kết phát hành dù mỗi dịch vụ có repository riêng.

~~~mermaid
flowchart TD
    O[Order service] --> DB[(Shared orders schema)]
    R[Reporting service] --> DB
    F[Fulfillment service] --> DB
~~~

Khi dịch vụ Đơn hàng đổi tên cột, nó phải tìm và cập nhật mọi truy vấn của consumer. Các dịch vụ cũng có thể vô tình dựa vào index, trigger, constraint hoặc quan hệ nội bộ mà chủ sở hữu không biết.

Các hướng giảm coupling:

- Mỗi dịch vụ sở hữu dữ liệu và schema của mình.
- Consumer đọc qua API hoặc read model được công bố.
- Dùng event để phân phối thay đổi cần thiết cho consumer.
- Tạo projection riêng theo nhu cầu đọc.
- Quản lý migration và contract ở ranh giới sở hữu dữ liệu.
- Nếu cần chia sẻ dữ liệu, xác định rõ quyền đọc, version và chính sách tương thích.

Tách database không nhất thiết có nghĩa phải có một máy chủ database riêng cho mỗi dịch vụ. Quan trọng là quyền sở hữu schema và quyền thay đổi phải rõ; dịch vụ khác không tự ý phụ thuộc vào bảng nội bộ.

Nếu báo cáo cần truy vấn dữ liệu từ nhiều nguồn, một read model hoặc kho phân tích có thể phù hợp hơn việc truy vấn trực tiếp các bảng ghi của nhiều dịch vụ.

## 8. Shared library có thể tạo liên kết phát hành

Thư viện dùng chung giúp tái sử dụng kiểu dữ liệu, client hoặc logic. Nhưng nếu nhiều dịch vụ phụ thuộc vào cùng một package và thay đổi của package buộc tất cả phải nâng cấp đồng thời, thư viện đã trở thành điểm release coupling.

Ví dụ, package `company-domain-model` chứa `Order`, `Customer` và `Payment` được import trực tiếp bởi nhiều dịch vụ. Một thay đổi trong `Order` có thể buộc mọi consumer build lại, dù mỗi dịch vụ chỉ cần một phần nhỏ của mô hình.

Cần phân biệt:

- **Thư viện nền tảng ổn định:** logging API, tracing API hoặc primitive có hợp đồng ổn định có thể được dùng rộng rãi.
- **Thư viện hợp đồng tích hợp:** DTO hoặc schema công bố có thể hữu ích nếu được version và quản lý tương thích.
- **Thư viện triển khai dùng chung:** code nghiệp vụ hoặc ORM entity dùng chung giữa các dịch vụ thường làm lộ chi tiết và tạo phụ thuộc phát hành mạnh.

Một số biện pháp:

- Giữ shared library nhỏ và có chủ sở hữu.
- Không chia sẻ entity hoặc cấu trúc persistence nội bộ.
- Áp dụng semantic versioning và công bố breaking change rõ.
- Hỗ trợ nhiều phiên bản trong thời gian chuyển tiếp nếu cần.
- Để consumer chọn thời điểm nâng cấp khi hợp đồng còn tương thích.
- Dùng schema/protocol làm hợp đồng khi phù hợp thay vì import toàn bộ code implementation.

Không cần loại bỏ mọi thư viện dùng chung. Hãy đánh giá liệu thư viện chia sẻ một abstraction ổn định hay đang buộc nhiều dịch vụ dùng chung một mô hình triển khai.

## 9. Quản lý version API và sự kiện

Versioning giúp consumer và producer có thể chuyển đổi theo kế hoạch. Nhưng tăng số version không tự giải quyết coupling nếu mọi consumer vẫn phải nâng cấp cùng lúc hoặc producer không duy trì phiên bản cũ đủ lâu.

Với API, có thể dùng:

- Phiên bản endpoint như `/v1` và `/v2` khi thay đổi không tương thích.
- Header hoặc media type version nếu hệ thống đã có quy ước rõ.
- Quy tắc deprecation với thời hạn hỗ trợ.
- Tài liệu migration và ví dụ request/response.
- Telemetry để xác định consumer nào còn dùng version cũ.

Với event, cần quản lý schema và ngữ nghĩa:

- Thêm field tùy chọn có mặc định rõ nếu tương thích.
- Không đổi ý nghĩa field đang tồn tại.
- Consumer bỏ qua field chưa biết khi hợp đồng cho phép.
- Dùng version mới hoặc event type mới cho thay đổi phá vỡ.
- Kiểm thử producer và consumer theo schema version.

Ví dụ event cũ:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 1,
  "orderId": "O-1042",
  "total": 250000
}
~~~

Phiên bản bổ sung dữ liệu:

~~~json
{
  "eventType": "OrderPlaced",
  "schemaVersion": 2,
  "orderId": "O-1042",
  "total": 250000,
  "currency": "VND"
}
~~~

Nếu consumer cũ có thể bỏ qua trường `currency` và ngữ nghĩa của `total` không đổi, có thể có giai đoạn tương thích. Nếu consumer bắt buộc biết tiền tệ để tính toán đúng, producer cần có kế hoạch nâng cấp consumer trước khi dựa vào trường mới.

Version là công cụ quản lý chuyển tiếp, không phải giấy phép để thay đổi schema tùy tiện.

## 10. Contract testing giúp xác nhận khả năng cùng tồn tại

Unit test của producer có thể xác nhận code nội bộ đúng, nhưng không chứng minh consumer thực tế hiểu hợp đồng. Contract testing kiểm tra những kỳ vọng ở ranh giới giữa các dịch vụ.

Một quy trình phổ biến:

1. Consumer mô tả request, response hoặc event mà nó cần.
2. Contract được lưu và version hóa.
3. Provider chạy kiểm thử để xác nhận có thể đáp ứng contract.
4. CI kiểm tra provider mới với các contract consumer đang được hỗ trợ.
5. Việc deploy được phép khi các phiên bản cần cùng tồn tại đều tương thích.

Ví dụ kỳ vọng của consumer:

~~~json
{
  "consumer": "reporting-service",
  "provider": "order-service",
  "request": {
    "method": "GET",
    "path": "/orders/O-1042"
  },
  "response": {
    "status": 200,
    "body": {
      "orderId": "O-1042",
      "customerName": "An"
    }
  }
}
~~~

Khi producer thêm `buyerName`, contract cũ vẫn phải pass trong giai đoạn chuyển tiếp. Sau khi consumer đã chuyển và contract cũ được retire có kiểm soát, provider mới có thể loại bỏ trường cũ.

Contract test không thay thế integration test, kiểm thử nghiệp vụ hoặc kiểm thử hiệu năng. Nó tập trung vào điều consumer thực sự dựa vào, giúp phát hiện breaking change trước khi triển khai.

### 10.1. Tránh kiểm thử contract quá chặt

Nếu contract ghi mọi trường không liên quan, thứ tự field hoặc chi tiết nội bộ, provider sẽ khó thay đổi dù consumer không phụ thuộc vào chúng. Contract nên phản ánh những gì consumer thực sự cần, không sao chép toàn bộ response.

Consumer-driven contract cũng cần được quản trị. Một consumer cũ nhưng không còn được sử dụng không nên giữ provider trong trạng thái tương thích vô thời hạn. Cần inventory, owner và thời hạn loại bỏ contract không còn hoạt động.

## 11. Tách triển khai khỏi kích hoạt bằng feature flag

Feature flag cho phép deploy code mới nhưng chỉ bật hành vi mới khi các điều kiện đã sẵn sàng. Điều này hữu ích khi cần rollout nhiều dịch vụ theo từng bước.

Ví dụ:

1. Deploy Order service có thể trả cả field cũ và field mới.
2. Deploy Reporting service có khả năng đọc field mới nhưng feature flag vẫn tắt.
3. Xác nhận cả hai dịch vụ chạy ổn định.
4. Bật flag để Reporting đọc field mới.
5. Theo dõi lỗi và mức sử dụng.
6. Khi an toàn, ngừng dùng field cũ và gỡ code tương thích.

Một số lưu ý:

- Flag cần có owner, mục đích và thời hạn.
- Không để flag tạm thời tồn tại vô hạn.
- Cần test cả nhánh bật và tắt.
- Flag không thay thế hợp đồng tương thích khi hai phiên bản cùng chạy.
- Nếu bật flag tạo ra một luồng dữ liệu mới, cần có rollback hoặc kill switch.
- Không để trạng thái flag trở thành một phụ thuộc toàn cục khó quan sát.

Feature flag giảm coupling thời điểm phát hành khi code có thể cùng tồn tại. Nó không biến một thay đổi phá vỡ thành tương thích.

## 12. Canary, rolling deployment và khả năng rollback

Rolling deployment đưa các instance của phiên bản mới lên từng phần trong khi phiên bản cũ vẫn đang phục vụ. Điều này đòi hỏi hai phiên bản có thể cùng hoạt động với dữ liệu, request và event trong giai đoạn chuyển tiếp.

Canary deployment đưa một tỷ lệ nhỏ traffic đến phiên bản mới để quan sát trước khi mở rộng. Nó giúp phát hiện lỗi sớm nhưng chỉ hữu ích nếu có metric và tiêu chí rollback rõ.

Để hỗ trợ rollout an toàn:

- Schema và API phải tương thích giữa phiên bản cũ và mới.
- Migration cần có khả năng coexist trong thời gian triển khai.
- Consumer cần xử lý event từ producer phiên bản trước và sau.
- Session, cache và serialization không được giả định chỉ có một phiên bản.
- Rollback phải tính đến dữ liệu đã được ghi bởi phiên bản mới.
- Có cách dừng rollout hoặc tắt tính năng nếu lỗi vượt ngưỡng.

Rollback code không tự đảo ngược dữ liệu. Ví dụ, nếu phiên bản mới ghi một trạng thái mà phiên bản cũ không hiểu, rollback có thể làm hệ thống lỗi. Vì vậy, tương thích dữ liệu phải được xem xét cùng tương thích binary/API.

## 13. Khi nào cần giữ một đợt phát hành phối hợp?

Không phải mọi release coupling đều có thể hoặc nên loại bỏ ngay. Một số thay đổi có thể cần phối hợp vì:

- Một bất biến nghiệp vụ phải được giữ trên nhiều thành phần trong cùng một bước chuyển đổi.
- Một giao thức hoặc định dạng cũ không hỗ trợ coexistence.
- Thay đổi mã hóa, xác thực hoặc khóa bảo mật cần chuyển đổi đồng bộ có kiểm soát.
- Dữ liệu phải được chuyển đổi trong một cửa sổ nhất quán không thể chia nhỏ.
- Hệ thống bên ngoài chỉ hỗ trợ một phiên bản tại một thời điểm.
- Một thay đổi lớn được thực hiện như migration có kế hoạch, rollback và kiểm soát rủi ro.

Trong trường hợp đó, hãy làm rõ phạm vi và thời hạn phối hợp. Một đợt release đồng bộ có thể là quyết định có chủ đích, miễn là nhóm hiểu chi phí, có kế hoạch rollback và không để nó trở thành cách phát hành mặc định cho mọi thay đổi.

Nếu hai dịch vụ luôn phải thay đổi cùng nhau vì cùng sở hữu một chính sách và cùng một dữ liệu, hãy xem lại ranh giới dịch vụ. Có thể chúng chưa phải hai đơn vị triển khai độc lập có ý nghĩa. Việc tách dịch vụ chỉ để có nhiều deployment unit có thể làm tăng chi phí điều phối.

## 14. Quy trình chẩn đoán và giảm release coupling

Khi phát hiện hai dịch vụ thường phải deploy cùng lúc, hãy thực hiện theo trình tự:

1. **Chọn một thay đổi cụ thể:** xác định release gần nhất bị chặn hoặc cần phối hợp.
2. **Lập bản đồ consumer:** liệt kê API, event, bảng dữ liệu, thư viện và cấu hình mà dịch vụ khác sử dụng.
3. **Xác định điểm phá vỡ:** thay đổi nào khiến phiên bản cũ và mới không thể cùng tồn tại?
4. **Phân loại coupling:** API, schema, library, event, config, runtime hoặc quy trình nghiệp vụ.
5. **Tìm owner hợp đồng:** ai có quyền thay đổi và thông báo deprecation?
6. **Thiết kế giai đoạn tương thích:** thêm trước, migrate sau, loại bỏ cuối cùng.
7. **Kiểm tra coexistence:** chạy contract test với phiên bản consumer đang được hỗ trợ.
8. **Tách deploy và activate:** dùng feature flag hoặc rollout khi phù hợp.
9. **Quan sát sử dụng cũ:** đo consumer còn dùng trường, endpoint hoặc event version nào.
10. **Gỡ phần cũ có kiểm soát:** chỉ contract sau khi có bằng chứng không còn consumer được hỗ trợ.
11. **Đánh giá lại ranh giới:** nếu luôn phải release cùng nhau, xem xét quyền sở hữu và ranh giới dịch vụ.

Ví dụ bảng điều tra:

| Dịch vụ | Hợp đồng đang dùng | Thay đổi dự kiến | Consumer cũ có thể cùng tồn tại? | Hành động |
|---|---|---|---|---|
| Order | REST response | Đổi `customerName` | Chưa | Thêm `buyerName`, giữ trường cũ |
| Reporting | REST consumer | Đọc `buyerName` | Có sau khi producer mở rộng | Deploy consumer mới |
| Order DB | `orders` schema | Đổi cột tên | Chưa | Expand-contract và backfill |
| Analytics | `OrderPlaced` event | Thêm `currency` | Có nếu field tùy chọn | Version/schema contract test |

## 15. Những sai lầm thường gặp

**Cho rằng mỗi dịch vụ có pipeline riêng là độc lập phát hành.** Nếu thay đổi vẫn buộc deploy đồng thời, release coupling còn tồn tại.

**Đổi API hoặc schema theo kiểu big-bang.** Producer và consumer phải nâng cấp cùng lúc, tạo cửa sổ lỗi và phối hợp khó khăn. Hãy dùng giai đoạn tương thích khi có thể.

**Dùng versioning cho mọi thay đổi nhỏ.** Quá nhiều version làm tăng chi phí hỗ trợ. Ưu tiên thay đổi tương thích; version mới dành cho thay đổi thực sự phá vỡ hoặc khác ngữ nghĩa.

**Giữ tương thích vô thời hạn.** Trường cũ, endpoint cũ và adapter cũ làm hệ thống phức tạp. Cần telemetry, owner và thời hạn deprecation.

**Dùng feature flag để che hợp đồng không tương thích.** Flag không giúp nếu deploy phiên bản mới đã làm consumer cũ lỗi trước khi flag bật.

**Chia sẻ schema database giữa các dịch vụ.** Một migration có thể buộc nhiều dịch vụ phối hợp. Hãy quản lý quyền sở hữu dữ liệu và công bố hợp đồng đọc/ghi rõ.

**Chia sẻ entity và code nghiệp vụ qua thư viện chung.** Consumer bị khóa vào cùng mô hình triển khai. Chia sẻ abstraction ổn định hoặc schema có version khi thực sự cần.

**Kiểm thử chỉ phiên bản mới nhất.** Production thường có phiên bản lệch nhau trong thời gian rollout. Hãy kiểm tra các tổ hợp cùng tồn tại được hỗ trợ.

**Cố loại bỏ mọi phối hợp.** Một số migration hoặc bất biến cần release có kế hoạch. Điều quan trọng là giới hạn, giải thích và quản lý rủi ro.

## Kết luận

Liên kết phát hành xảy ra khi một dịch vụ không thể triển khai thay đổi an toàn nếu dịch vụ khác không được nâng cấp hoặc phối hợp cùng lúc. Nguyên nhân thường nằm ở hợp đồng API, schema dùng chung, thư viện, event hoặc cấu hình không tương thích. Hãy thiết kế hợp đồng cho phép phiên bản cũ và mới cùng tồn tại, triển khai theo expand-contract, xác minh bằng contract testing và tách thời điểm deploy khỏi activate khi phù hợp. Nếu một cặp dịch vụ luôn phải phát hành cùng nhau, hãy đánh giá lại quyền sở hữu và ranh giới của chúng. Mục tiêu là cho phép mỗi thành phần thay đổi trong phạm vi hợp đồng rõ ràng, đồng thời vẫn phối hợp có chủ đích khi bất biến nghiệp vụ thực sự yêu cầu.
