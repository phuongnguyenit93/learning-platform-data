# Kiểm chứng nhận định bằng một kịch bản thay đổi cụ thể

Một thiết kế được gọi là liên kết lỏng thường được mô tả bằng nhận định như: “Thay đổi triển khai của một thành phần ít ảnh hưởng đến các thành phần còn lại”. Nhận định này chỉ hữu ích khi ta có thể kiểm tra nó bằng một thay đổi cụ thể, quan sát được thành phần nào phải sửa, hợp đồng nào còn nguyên và kiểm thử nào chứng minh hành vi vẫn đúng.

Bài học này dùng một kịch bản thay đổi nhà cung cấp gửi email để kiểm chứng nhận định đó. Ta xác định giả thuyết trước khi sửa, mô tả đường phụ thuộc, thực hiện cùng một thay đổi trên hai cách tổ chức mã, thu thập bằng chứng và rút ra kết luận có giới hạn. Cách làm này giúp đánh giá loose coupling dựa trên tác động thực tế thay vì chỉ dựa vào tên interface, số lượng lớp hoặc cảm giác rằng kiến trúc đã “sạch”.

Sau bài học này, bạn có thể:

- Chuyển một nhận định về loose coupling thành giả thuyết có thể kiểm chứng.
- Chọn một kịch bản thay đổi đủ cụ thể và xác định phạm vi thử nghiệm.
- Theo dõi thay đổi qua các phụ thuộc và hợp đồng cộng tác.
- Thu thập bằng chứng từ mã nguồn, diff và kết quả kiểm thử.
- Đánh giá kết quả mà không suy rộng quá mức từ một lần thử.

## 1. Từ nhận định chung đến giả thuyết kiểm chứng được

Giả sử nhóm phát triển có nhận định:

> Nếu thành phần nghiệp vụ phụ thuộc vào một hợp đồng gửi email ổn định, việc thay SDK hoặc nhà cung cấp email sẽ chủ yếu ảnh hưởng đến adapter tích hợp. Luồng nghiệp vụ gửi thông báo vẫn hoạt động mà không cần sửa.

Để kiểm chứng, hãy chuyển nhận định này thành giả thuyết có thể quan sát:

**Giả thuyết H1:** Khi thay SDK của nhà cung cấp email và thay đổi cách biểu diễn phản hồi của SDK, nếu hợp đồng `MessageSender` và ngữ nghĩa của nó không đổi, module nghiệp vụ `WelcomeNotificationService` không cần thay đổi. Adapter mới phải tiếp tục đáp ứng hợp đồng; kiểm thử nghiệp vụ và kiểm thử hợp đồng phải xác nhận hành vi cần thiết.

Giả thuyết này có ba phần cần kiểm tra:

1. **Phạm vi mã thay đổi:** module nào phải sửa khi SDK đổi?
2. **Tính ổn định của hợp đồng:** chữ ký và ý nghĩa của `MessageSender` có giữ nguyên không?
3. **Tính đúng đắn của hành vi:** thông báo vẫn được gửi với đúng người nhận, nội dung và cách xử lý kết quả/lỗi không?

Không nên dùng giả thuyết mơ hồ như “hệ thống dễ bảo trì hơn” nếu chưa xác định dấu hiệu nào sẽ chứng minh điều đó. Một giả thuyết tốt nói rõ điều kiện thay đổi, thành phần được kỳ vọng không đổi và bằng chứng cần thu thập.

## 2. Kịch bản thay đổi: nhà cung cấp email đổi SDK

Một ứng dụng gửi email chào mừng khi tài khoản mới được tạo. Ban đầu, ứng dụng dùng SDK của nhà cung cấp A. SDK có kiểu phản hồi `VendorAMailResponse` với các trường `messageId` và `accepted`.

Nhà cung cấp phát hành phiên bản SDK mới với thay đổi giả định sau:

| Thành phần SDK cũ | Thành phần SDK mới |
|---|---|
| Lớp `VendorAMailClient` | Lớp `VendorBMailClient` |
| Phương thức `send(...)` | Phương thức `submit(...)` |
| `VendorAMailResponse.messageId` | `VendorBReceipt.reference` |
| `VendorAMailResponse.accepted` | `VendorBReceipt.state` với các giá trị mới |
| Ngoại lệ `VendorAMailException` | Ngoại lệ `VendorBTransportException` |

Đây là thay đổi triển khai có chủ đích trong kịch bản. Nghiệp vụ vẫn cần gửi cùng một email chào mừng; người nhận, tiêu đề, nội dung và ý nghĩa “nhà cung cấp đã chấp nhận yêu cầu gửi” không đổi. Giả định rằng hợp đồng của ứng dụng vẫn đủ để biểu diễn kết quả và lỗi cần thiết.

Phạm vi kiểm chứng là luồng gửi email chào mừng. Không thay đổi quy tắc đăng ký tài khoản, mẫu nội dung, chính sách đồng ý nhận email hoặc yêu cầu nghiệp vụ khác. Giữ các điều kiện này cố định giúp ta biết kết quả quan sát được đến từ thay đổi SDK hay từ một yêu cầu khác.

## 3. Trường hợp A: nghiệp vụ phụ thuộc trực tiếp vào SDK

Trong thiết kế phụ thuộc chặt, lớp nghiệp vụ biết trực tiếp lớp client, kiểu phản hồi và ngoại lệ của nhà cung cấp:

```java
final class WelcomeNotificationService {
    private final VendorAMailClient mailClient;

    WelcomeNotificationService(VendorAMailClient mailClient) {
        this.mailClient = mailClient;
    }

    void sendWelcome(String email, String name) {
        VendorAMailResponse response = mailClient.send(
            email,
            "Chào mừng",
            "Xin chào " + name
        );

        if (!response.accepted()) {
            throw new VendorAMailException("Email chưa được chấp nhận");
        }
    }
}
```

`WelcomeNotificationService` chứa quy tắc gọi API và hiểu chi tiết phản hồi của nhà cung cấp. Khi chuyển sang SDK mới, lớp này có thể phải đổi tên kiểu, phương thức, cách đọc trạng thái và cách bắt lỗi.

Đồ thị phụ thuộc ở mức mã nguồn:

```mermaid
flowchart LR
    Registration[RegistrationService] --> Welcome[WelcomeNotificationService]
    Welcome --> VendorA[VendorAMailClient / SDK A]
    Welcome --> VendorResponse[VendorAMailResponse]
```

Khi thay SDK, tác động dự kiến bao gồm mã nghiệp vụ, cấu hình khởi tạo, kiểm thử tạo phản hồi của SDK và những nơi khác đang tham chiếu các kiểu của nhà cung cấp. Nếu ngoại lệ của SDK bị đưa ra ngoài, các thành phần gọi phía trên cũng có thể phụ thuộc vào cách lỗi được biểu diễn.

## 4. Trường hợp B: nghiệp vụ phụ thuộc vào hợp đồng

Trong thiết kế liên kết lỏng, xác định hợp đồng thuộc ngôn ngữ của ứng dụng và đặt phần chuyển đổi SDK trong adapter:

```java
record Message(String recipient, String subject, String body) {}

record SendReceipt(String providerReference) {}

interface MessageSender {
    SendReceipt send(Message message);
}

final class WelcomeNotificationService {
    private final MessageSender sender;

    WelcomeNotificationService(MessageSender sender) {
        this.sender = sender;
    }

    void sendWelcome(String email, String name) {
        Message message = new Message(
            email,
            "Chào mừng",
            "Xin chào " + name
        );
        sender.send(message);
    }
}
```

Adapter cho SDK cũ triển khai hợp đồng này và chuyển đổi phản hồi của nhà cung cấp sang `SendReceipt`:

```java
final class VendorAMailAdapter implements MessageSender {
    private final VendorAMailClient client;

    VendorAMailAdapter(VendorAMailClient client) {
        this.client = client;
    }

    public SendReceipt send(Message message) {
        VendorAMailResponse response = client.send(
            message.recipient(),
            message.subject(),
            message.body()
        );

        if (!response.accepted()) {
            throw new MessageDeliveryException("Nhà cung cấp từ chối email");
        }
        return new SendReceipt(response.messageId());
    }
}
```

Khi thay SDK, tạo adapter mới triển khai cùng hợp đồng `MessageSender`. Adapter mới chịu trách nhiệm gọi `VendorBMailClient.submit(...)`, chuyển đổi `VendorBReceipt.state` sang kết quả ứng dụng và ánh xạ lỗi vận chuyển sang lỗi mà ứng dụng hiểu.

```java
final class VendorBMailAdapter implements MessageSender {
    private final VendorBMailClient client;

    VendorBMailAdapter(VendorBMailClient client) {
        this.client = client;
    }

    public SendReceipt send(Message message) {
        VendorBReceipt receipt = client.submit(
            message.recipient(),
            message.subject(),
            message.body()
        );

        if (!receipt.wasAccepted()) {
            throw new MessageDeliveryException("Nhà cung cấp từ chối email");
        }
        return new SendReceipt(receipt.reference());
    }
}
```

Đồ thị phụ thuộc mã nguồn sau khi tách hợp đồng:

```mermaid
flowchart LR
    Registration[RegistrationService] --> Welcome[WelcomeNotificationService]
    Welcome --> Contract[MessageSender]
    Adapter[VendorBMailAdapter] -. triển khai .-> Contract
    Adapter --> SDK[Vendor B SDK]
```

`WelcomeNotificationService` biết `MessageSender`, `Message` và `SendReceipt`. Nó không biết adapter cụ thể hoặc kiểu của SDK. Điểm lắp ghép ứng dụng (composition root) cung cấp `VendorBMailAdapter` qua dependency injection. Việc thay implementation diễn ra tại ranh giới tích hợp.

## 5. Đặt điều kiện kiểm chứng trước khi thay đổi

Để so sánh có ý nghĩa, cần giữ cố định các điều kiện sau:

| Điều kiện | Giá trị giữ cố định trong kịch bản |
|---|---|
| Mục tiêu nghiệp vụ | Gửi email chào mừng sau khi tài khoản được tạo |
| Người nhận | Địa chỉ email hợp lệ của tài khoản mới |
| Nội dung | Cùng tiêu đề và nội dung email |
| Ý nghĩa kết quả | Xác định yêu cầu gửi đã được nhà cung cấp chấp nhận |
| Chính sách lỗi | Lỗi vận chuyển hoặc từ chối phải được báo theo hợp đồng ứng dụng |
| Hệ thống kiểm thử | Dùng client giả hoặc môi trường sandbox có phản hồi kiểm soát được |
| Thay đổi được thử | Chỉ thay SDK và adapter tích hợp với nhà cung cấp |

Trước khi sửa, ghi lại trạng thái ban đầu: mã nào tham chiếu trực tiếp SDK, những bài kiểm thử nào đang xác minh luồng gửi và hợp đồng công khai hiện tại là gì. Có thể dùng tìm kiếm mã nguồn, dependency graph của công cụ build và danh sách kiểm thử để lập đường cơ sở.

Không nên đếm số file thay đổi một cách máy móc. Một thay đổi trong một file có thể phá vỡ hợp đồng dùng bởi nhiều module; ngược lại, một lần di chuyển adapter có thể chạm vài file cấu hình và kiểm thử mà vẫn giữ nguyên nghiệp vụ. Hãy ghi cả phạm vi mã lẫn ý nghĩa của thay đổi.

## 6. Tiến hành kịch bản và thu thập bằng chứng

Thực hiện cùng một thay đổi trong hai thiết kế hoặc so sánh hai nhánh triển khai có cùng điều kiện.

### Bước 1: chụp đường cơ sở

Ghi lại:

- Các module tham chiếu trực tiếp SDK cũ.
- Chữ ký và kiểu dữ liệu mà `WelcomeNotificationService` sử dụng.
- Các kiểu lỗi mà lớp nghiệp vụ hoặc bên gọi phải hiểu.
- Kết quả kiểm thử cho trường hợp gửi thành công, bị từ chối và lỗi vận chuyển.

### Bước 2: thay SDK

Đổi client, phương thức, kiểu phản hồi và kiểu lỗi theo kịch bản. Giữ nguyên mục tiêu nghiệp vụ. Nếu có thay đổi bắt buộc trong cấu hình khởi tạo hoặc tệp dependency, ghi nhận nó riêng với thay đổi trong logic nghiệp vụ.

### Bước 3: ghi nhận phạm vi sửa đổi

Với mỗi file hoặc module thay đổi, ghi lý do:

- Do mã nguồn tham chiếu trực tiếp kiểu SDK?
- Do hợp đồng công khai đã thay đổi?
- Do cấu hình lắp ghép phải chọn adapter mới?
- Do kiểm thử đang phụ thuộc vào chi tiết SDK?
- Hay do hành vi nghiệp vụ thực sự thay đổi?

Phân loại lý do giúp phân biệt thay đổi cần thiết với thay đổi lan truyền do ranh giới kém.

### Bước 4: chạy kiểm thử theo ranh giới

- Kiểm thử đơn vị của `WelcomeNotificationService` với một `FakeMessageSender` để xác minh người nhận và nội dung được truyền đúng.
- Kiểm thử hợp đồng của `VendorBMailAdapter` để xác minh trạng thái được ánh xạ đúng, mã tham chiếu được giữ và lỗi SDK được chuyển thành lỗi ứng dụng.
- Kiểm thử tích hợp với sandbox hoặc client giả có giao thức tương ứng để xác minh cấu hình và cách gọi adapter.
- Kiểm thử luồng đăng ký để xác minh việc tạo tài khoản vẫn kích hoạt thông báo theo quy tắc đã định.

### Bước 5: so sánh với giả thuyết

Đối chiếu phạm vi thay đổi, hợp đồng và kết quả kiểm thử với H1. Nếu module nghiệp vụ không đổi nhưng kiểm thử hợp đồng của adapter thất bại, giả thuyết về khả năng cô lập mã có thể đúng một phần, nhưng hành vi tích hợp chưa được bảo đảm. Nếu kiểm thử đều xanh nhưng mã nghiệp vụ vẫn phải sửa vì kiểu SDK lọt qua hợp đồng, ranh giới chưa đạt mục tiêu.

## 7. Bảng bằng chứng cần quan sát

Một báo cáo kiểm chứng có thể dùng bảng sau để ghi kết quả thực tế:

| Hạng mục | Thiết kế phụ thuộc trực tiếp | Thiết kế qua hợp đồng |
|---|---|---|
| Nơi tham chiếu SDK | `WelcomeNotificationService` và có thể cả bên gọi | Adapter của nhà cung cấp |
| Thay kiểu phản hồi SDK | Có thể lan vào logic nghiệp vụ | Chuyển đổi trong adapter |
| Chữ ký hợp đồng nghiệp vụ | Gắn với kiểu nhà cung cấp | Dùng `Message`, `SendReceipt`, `MessageDeliveryException` |
| Thay đổi tại composition root | Có thể phải đổi kiểu khởi tạo ở nhiều nơi | Chọn adapter mới tại điểm lắp ghép |
| Unit test nghiệp vụ | Có nguy cơ dựng kiểu phản hồi SDK | Dùng `FakeMessageSender` |
| Contract test adapter | Có thể trộn với kiểm thử nghiệp vụ | Kiểm tra riêng ánh xạ SDK sang hợp đồng |
| Kết quả cần xác nhận | Luồng nghiệp vụ vẫn đúng sau khi cập nhật nhiều điểm | Luồng nghiệp vụ vẫn đúng khi hợp đồng giữ nguyên |

Bảng trên là **dự đoán cần kiểm tra**, không phải kết quả đo được của một dự án cụ thể. Khi thực hiện trên mã nguồn thật, hãy thay các mô tả dự kiến bằng file, module, diff và kết quả kiểm thử thực tế. Nếu một cột không khớp với dự đoán, ghi lại nguyên nhân thay vì điều chỉnh bằng chứng để bảo vệ giả thuyết.

## 8. Tiêu chí kết luận

H1 được hỗ trợ trong kịch bản này khi có đủ bằng chứng sau:

1. `WelcomeNotificationService` không tham chiếu `VendorBMailClient`, `VendorBReceipt` hoặc ngoại lệ riêng của SDK mới.
2. Hợp đồng `MessageSender` và ý nghĩa của kết quả/lỗi không đổi trong phạm vi yêu cầu nghiệp vụ đã giữ cố định.
3. Thay đổi SDK được xử lý trong adapter và cấu hình lắp ghép cần thiết.
4. Kiểm thử hợp đồng xác nhận adapter mới chuyển đổi phản hồi và lỗi đúng.
5. Kiểm thử nghiệp vụ và luồng đăng ký xác nhận email vẫn được tạo với dữ liệu chính xác.

H1 chưa được hỗ trợ hoặc cần điều chỉnh nếu:

- Kiểu SDK xuất hiện trong chữ ký hoặc dữ liệu mà lớp nghiệp vụ sử dụng.
- Module nghiệp vụ phải thay đổi vì cách gọi hoặc trạng thái riêng của nhà cung cấp.
- Adapter mới không giữ được ý nghĩa kết quả hoặc lỗi đã cam kết.
- Kiểm thử chỉ xanh nhờ mock mô phỏng chi tiết cũ, trong khi hợp đồng thật đã đổi.
- Thay đổi nhà cung cấp làm thay đổi yêu cầu nghiệp vụ, ví dụ cách xác định trạng thái gửi hoặc quy tắc xử lý từ chối.

Trong trường hợp cuối, không thể kỳ vọng adapter tự hấp thụ một thay đổi ngữ nghĩa nghiệp vụ. Nếu nhà cung cấp mới không còn cung cấp cùng ý nghĩa “đã chấp nhận gửi”, nhóm cần quyết định cách biểu diễn trạng thái mới và có thể phải cập nhật hợp đồng cùng các bên sử dụng. Loose coupling không loại bỏ thay đổi cần thiết; nó giúp nhận diện rõ nơi thay đổi thuộc về.

## 9. Kiểm chứng bằng quan sát thay vì chỉ đếm file

Số file hoặc số dòng thay đổi có thể hữu ích để mô tả diff, nhưng không phải thước đo đầy đủ của coupling. Hãy xem xét thêm:

- **Phạm vi kiến thức:** có bao nhiêu module phải biết tên lớp, kiểu dữ liệu hoặc ngoại lệ của nhà cung cấp?
- **Phạm vi hợp đồng:** thay đổi nội bộ có buộc thay đổi chữ ký hoặc schema mà bên sử dụng nhìn thấy không?
- **Phạm vi kiểm thử:** kiểm thử nghiệp vụ có cần sửa khi chỉ đổi SDK không, và kiểm thử adapter có phát hiện sai lệch chuyển đổi không?
- **Khả năng thay thế:** có thể thay adapter bằng implementation khác mà không sửa logic nghiệp vụ không?
- **Khả năng định vị lỗi:** khi kiểm thử thất bại, có thể xác định lỗi nằm ở quy tắc nghiệp vụ, hợp đồng hay adapter không?

Một thiết kế có thể có thêm adapter, DTO và cấu hình, do đó số file thay đổi có thể tăng. Nếu các thay đổi ấy nằm đúng ở ranh giới tích hợp, trong khi module nghiệp vụ và hợp đồng ổn định, đó vẫn là bằng chứng tốt cho việc khoanh vùng thay đổi.

## 10. Giới hạn của một kịch bản kiểm chứng

Một kịch bản thay SDK chỉ kiểm tra một loại thay đổi và một đường phụ thuộc. Kết quả tốt không chứng minh mọi phần của hệ thống đều liên kết lỏng. Những thay đổi khác có thể làm lộ vấn đề khác, chẳng hạn:

- Thay đổi chính sách gửi email hoặc yêu cầu đồng ý nhận thông báo.
- Thay đổi schema dữ liệu người nhận.
- Thay đổi ngữ nghĩa retry, idempotency hoặc trạng thái giao nhận.
- Thay đổi thứ tự xử lý hoặc cách phát sự kiện sau khi tạo tài khoản.
- Thay đổi timeout, giới hạn tốc độ hoặc cơ chế xác thực của nhà cung cấp.

Để tăng độ tin cậy, hãy lặp lại cách kiểm chứng với các kịch bản đại diện cho những ranh giới dễ biến động khác. Chọn tình huống từ lịch sử thay đổi, sự cố hoặc kế hoạch thay thế triển khai của hệ thống. Ghi rõ điều kiện và phạm vi mỗi lần thử để có thể so sánh kết quả.

## 11. Mẫu ghi nhận kết quả kiểm chứng

Khi thực hiện trên một dự án thật, có thể ghi nhận ngắn gọn theo mẫu:

| Trường | Nội dung cần ghi |
|---|---|
| Nhận định | Thành phần nghiệp vụ ít bị ảnh hưởng khi thay triển khai phía sau |
| Kịch bản | Thay SDK/nhà cung cấp nào, phần nào của API thay đổi |
| Điều kiện cố định | Hành vi nghiệp vụ và dữ liệu đầu vào nào không đổi |
| Giả thuyết | Module nào dự kiến không phải sửa; hợp đồng nào phải giữ |
| Phạm vi thay đổi thực tế | Danh sách module/file và lý do từng thay đổi |
| Kiểm thử | Unit, contract, integration và luồng nghiệp vụ đã chạy |
| Bằng chứng | Diff, kết quả kiểm thử, hợp đồng trước/sau và log phù hợp đã loại dữ liệu nhạy cảm |
| Kết luận | Được hỗ trợ, bị bác bỏ hay cần giới hạn lại giả thuyết |
| Giới hạn | Kịch bản nào chưa được kiểm tra và rủi ro còn lại |

Không đưa token, địa chỉ email thật hoặc dữ liệu cá nhân vào log và bằng chứng chia sẻ. Có thể dùng dữ liệu giả hoặc sandbox để tái lập tình huống.

## Ghi nhớ

Muốn kiểm chứng loose coupling, hãy biến nhận định thành giả thuyết có điều kiện và quan sát được. Trong kịch bản thay SDK email, ta giữ nguyên nghiệp vụ, thay đổi duy nhất triển khai nhà cung cấp rồi kiểm tra module nào phải sửa, hợp đồng nào còn ổn định và hành vi nào được kiểm chứng. Bằng chứng cần gồm diff, sơ đồ phụ thuộc, kiểm thử nghiệp vụ, contract test và kiểm thử tích hợp. Một lần thử chỉ hỗ trợ kết luận trong phạm vi kịch bản đó; nó không chứng minh toàn hệ thống luôn liên kết lỏng.
