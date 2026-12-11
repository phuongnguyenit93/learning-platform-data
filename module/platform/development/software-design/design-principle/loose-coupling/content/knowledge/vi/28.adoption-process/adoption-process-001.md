# Làm rõ mục tiêu thay đổi, kiểm thử hoặc thay thế cần đạt

Khi một thành phần phụ thuộc trực tiếp vào SDK, cơ sở dữ liệu, framework hoặc dịch vụ bên ngoài, nhóm phát triển thường muốn thêm interface, adapter hoặc cơ chế tiêm phụ thuộc. Nhưng nếu chưa làm rõ lý do và kết quả cần đạt, nhóm dễ tạo thêm lớp mà không giải quyết được vấn đề đang gặp. Có thể thay một thư viện mà luồng nghiệp vụ vẫn phụ thuộc vào kiểu dữ liệu cũ; có thể viết mock cho kiểm thử nhưng hành vi quan trọng vẫn không được kiểm tra; hoặc có thể tách một adapter mà chi phí vận hành tăng lên nhưng khả năng thay đổi không cải thiện.

Trong **thiết kế thành phần liên kết lỏng**, mục tiêu là giảm tác động dây chuyền khi thay đổi triển khai, trong khi vẫn giữ hợp đồng cộng tác rõ ràng. Bước đầu tiên của quy trình áp dụng là diễn đạt kết quả mong muốn một cách cụ thể: cần thay đổi điều gì, cần kiểm thử độc lập phần nào, hoặc cần thay thế thành phần nào. Kết quả đó sẽ định hướng ranh giới cần tạo và giúp nhóm biết khi nào công việc đã hoàn tất.

## Vì sao phải xác định mục tiêu trước khi thiết kế

Một yêu cầu như “làm code linh hoạt hơn” chưa đủ để chọn giải pháp. Nó không chỉ ra phụ thuộc nào đang gây khó khăn, tình huống nào cần hỗ trợ, hay mức độ độc lập nào là cần thiết. Một nhóm có thể phản ứng bằng cách tạo nhiều interface và factory, nhưng người dùng vẫn phải sửa nhiều module khi thay đổi một nhà cung cấp.

Hãy chuyển mong muốn chung thành một kết quả có thể quan sát:

| Mong muốn chung | Mục tiêu cụ thể hơn |
| --- | --- |
| Code dễ thay đổi | Có thể thay SDK gửi thông báo mà không sửa quy tắc xử lý đơn hàng |
| Dễ kiểm thử | Có thể kiểm tra chính sách hoàn tiền mà không gọi mạng hoặc tạo tài khoản ở nhà cung cấp |
| Dễ thay thế cơ sở dữ liệu | Có thể chạy cùng bộ kiểm thử hợp đồng với hai adapter lưu trữ và giữ nguyên hành vi đọc ghi đã cam kết |
| Giảm phụ thuộc | Module nghiệp vụ không import package của nhà cung cấp hoặc kiểu entity của ORM |
| Phát hành độc lập | Thay đổi triển khai nội bộ không buộc các consumer tương thích phải phát hành cùng thời điểm |

Mục tiêu càng rõ, nhóm càng dễ xác định ranh giới nào có giá trị. Một adapter chỉ cần tồn tại khi nó bảo vệ được hợp đồng hoặc cô lập một quyết định có khả năng thay đổi.

## Ba loại mục tiêu thường gặp

### 1. Mục tiêu thay đổi triển khai

Nhóm cần thay một công nghệ hoặc nhà cung cấp mà không làm lan thay đổi vào logic nghiệp vụ. Ví dụ, ứng dụng đang dùng `LegacyMailSdk` để gửi email và muốn chuyển sang nhà cung cấp mới vì giới hạn khu vực, chi phí hoặc độ tin cậy.

Hãy mô tả rõ:

- Thành phần triển khai nào có thể thay đổi: SDK, giao thức, cơ sở dữ liệu, framework hay dịch vụ từ xa.
- Phần nào phải giữ ổn định: quy tắc nghiệp vụ, dữ liệu đầu vào, kết quả mà bên gọi sử dụng.
- Phạm vi thay đổi được phép: adapter, cấu hình, mapping, migration hay cả hợp đồng công khai.
- Có cần chạy đồng thời phiên bản cũ và mới trong giai đoạn chuyển tiếp không.

Ví dụ về mục tiêu đủ cụ thể: “Thay nhà cung cấp email bằng cách triển khai một adapter mới cho hợp đồng `NotificationPort`; luồng tạo đơn và chính sách gửi thông báo không phải sửa; hệ thống vẫn ghi nhận được kết quả gửi và lỗi theo các trạng thái nội bộ đã định nghĩa.”

### 2. Mục tiêu kiểm thử độc lập

Nhóm cần kiểm tra logic mà không phải khởi tạo hạ tầng thật hoặc phụ thuộc vào trạng thái bên ngoài. Ví dụ, quy tắc tính phí giao hàng đang gọi API hãng vận chuyển, khiến mỗi lần chạy kiểm thử đều cần mạng và dữ liệu tài khoản.

Hãy xác định:

- Quy tắc hoặc trường hợp sử dụng nào cần kiểm thử độc lập.
- Đầu vào và kết quả nào chứng minh quy tắc hoạt động đúng.
- Phụ thuộc nào cần fake hoặc stub để điều khiển tình huống.
- Hành vi tích hợp nào vẫn cần kiểm thử với adapter thật hoặc môi trường kiểm thử.

Ví dụ mục tiêu: “Có thể kiểm tra quy tắc miễn phí giao hàng theo giá trị đơn và khu vực bằng fake `ShippingRatePort`; kiểm thử không cần gọi API hãng vận chuyển; adapter vẫn có kiểm thử riêng để xác nhận ánh xạ yêu cầu và phản hồi.”

Mục tiêu này không có nghĩa là mọi kiểm thử đều phải mock. Các truy vấn, transaction, serialization và hành vi giao thức vẫn cần kiểm thử tích hợp phù hợp. Điều cần đạt là tách được kiểm thử chính sách nghiệp vụ khỏi việc khởi động phụ thuộc bên ngoài.

### 3. Mục tiêu thay thế thành phần

Nhóm cần thay một thành phần cụ thể nhưng vẫn giữ hành vi mà các bên cộng tác đang dựa vào. Ví dụ, chuyển từ ORM sang truy cập SQL trực tiếp hoặc từ cơ sở dữ liệu quan hệ sang document database.

Hãy nêu rõ:

- Thành phần hiện tại và thành phần đích.
- Hành vi, dữ liệu và hợp đồng cần bảo toàn.
- Cách chuyển đổi dữ liệu, trạng thái và lỗi.
- Cách chạy song song, chuyển lưu lượng, xác nhận kết quả và rollback.
- Điều kiện để ngừng vận hành thành phần cũ.

Ví dụ mục tiêu: “Thay ORM hiện tại bằng adapter SQL mới; entity miền không kế thừa lớp ORM; các trường hợp sử dụng chỉ phụ thuộc repository port; dữ liệu đơn hàng, khóa định danh, trạng thái và kiểm soát cập nhật đồng thời được bảo toàn sau chuyển đổi.”

## Viết mục tiêu theo cấu trúc có thể kiểm chứng

Một mục tiêu thực tế nên mô tả bối cảnh, thay đổi cần đạt, phần phải giữ ổn định và bằng chứng chấp nhận. Có thể dùng cấu trúc sau trong ghi chú thiết kế hoặc ticket:

```text
Bối cảnh:
Phụ thuộc hiện tại gây trở ngại gì và trong tình huống nào?

Mục tiêu:
Thay đổi, kiểm thử độc lập hoặc thay thế thành phần nào?

Phần cần giữ ổn định:
Quy tắc nghiệp vụ, hợp đồng, dữ liệu hoặc hành vi nào không được thay đổi?

Phạm vi:
Module, luồng xử lý, adapter và consumer nào chịu ảnh hưởng?

Tiêu chí chấp nhận:
Bằng chứng quan sát được nào cho thấy mục tiêu đã đạt?

Ràng buộc và ngoài phạm vi:
Điều kiện kỹ thuật, vận hành, thời gian hoặc tương thích nào cần giữ?
Những việc nào không nằm trong lần thay đổi này?
```

Không nhất thiết phải dùng đúng mẫu này cho mọi thay đổi nhỏ. Với một chỉnh sửa hẹp, một đoạn mô tả và vài tiêu chí kiểm chứng có thể đủ. Với thay đổi lưu trữ hoặc nhà cung cấp có rủi ro cao, cần ghi rõ kế hoạch dữ liệu, rollback và người chịu trách nhiệm.

## Ví dụ xuyên suốt: thay nhà cung cấp tính phí vận chuyển

Một ứng dụng thương mại điện tử đang gọi SDK của hãng vận chuyển trực tiếp trong `CheckoutService`:

```ts
class CheckoutService {
  async calculateDelivery(order: Order) {
    const client = new FastShipSdk(process.env.FASTSHIP_KEY!);
    const quote = await client.rates.get({
      postalCode: order.deliveryPostalCode,
      weightGrams: order.weightGrams,
    });

    return quote.totalPrice;
  }
}
```

Nhóm muốn thêm nhà vận chuyển thứ hai và kiểm thử quy tắc miễn phí vận chuyển mà không gọi mạng. Nếu chỉ ghi “thêm adapter để dễ mở rộng”, nhóm chưa biết cần giữ hợp đồng nào và cần chứng minh điều gì.

Mục tiêu được làm rõ như sau:

| Thành phần | Mô tả |
| --- | --- |
| Bối cảnh | `CheckoutService` khởi tạo SDK và phụ thuộc vào kiểu phản hồi của FastShip |
| Mục tiêu | Cho phép chọn một trong hai hãng vận chuyển bằng adapter tương ứng |
| Phần cần giữ ổn định | Quy tắc chọn dịch vụ, miễn phí vận chuyển và kết quả giá mà checkout sử dụng |
| Kiểm thử độc lập | Kiểm thử quy tắc miễn phí và lựa chọn hãng bằng fake `ShippingRatePort` |
| Phạm vi | `CheckoutService`, hợp đồng giá vận chuyển, hai adapter và cấu hình khởi tạo |
| Tiêu chí chấp nhận | Checkout không import SDK; cả hai adapter triển khai cùng port; bộ kiểm thử nghiệp vụ chạy không cần mạng |
| Ngoài phạm vi | Thay đổi giao diện chọn địa chỉ hoặc viết lại toàn bộ quy trình checkout |

Từ mục tiêu này, nhóm có thể thiết kế hợp đồng nhỏ:

```ts
type ShippingQuoteRequest = {
  postalCode: string;
  weightGrams: number;
};

type ShippingQuote = {
  amountMinor: number;
  currency: string;
  estimatedDays: number;
};

interface ShippingRatePort {
  quote(request: ShippingQuoteRequest): Promise<ShippingQuote>;
}
```

Hai adapter chuyển đổi hợp đồng này sang SDK của từng nhà vận chuyển. `CheckoutService` phụ thuộc vào `ShippingRatePort` và nhận implementation qua constructor. Một fake có thể trả về mức giá xác định để kiểm tra chính sách miễn phí vận chuyển. Tiêu chí chấp nhận giờ đây có thể kiểm tra bằng mã nguồn, kiểm thử và cấu hình ứng dụng.

```mermaid
flowchart TD
    C[CheckoutService] --> P[ShippingRatePort]
    P -.-> A[FastShip Adapter]
    P -.-> B[OtherCarrier Adapter]
    A --> S[FastShip SDK]
    B --> O[Other Carrier SDK]
    T[Composition Root] -. "selects implementation" .-> P
```

Điều quan trọng là mục tiêu đã quyết định phần nào cần ổn định. Nếu sau này nhà cung cấp thay đổi cấu trúc phản hồi, adapter sẽ chuyển đổi cấu trúc đó. Nếu chính sách tính phí thay đổi, phần nghiệp vụ được cập nhật theo yêu cầu mới mà không cần sửa cách gọi SDK.

## Chuyển mục tiêu thành tiêu chí chấp nhận

Tiêu chí chấp nhận nên có thể quan sát hoặc kiểm tra. Tránh các câu như “code sạch hơn”, “dễ bảo trì hơn” nếu không có bằng chứng đi kèm. Có thể dùng các nhóm tiêu chí sau:

| Nhóm | Câu hỏi kiểm chứng | Ví dụ bằng chứng |
| --- | --- | --- |
| Phụ thuộc | Module nghiệp vụ còn import SDK hoặc ORM không? | Kiểm tra import, dependency graph hoặc ranh giới module |
| Hợp đồng | Các implementation có cùng đáp ứng thao tác và ngữ nghĩa không? | Bộ kiểm thử hợp đồng chạy trên từng adapter |
| Hành vi | Quy tắc nghiệp vụ có giữ nguyên qua thay đổi không? | Unit test hoặc characterization test trước và sau |
| Khả năng kiểm thử | Có thể điều khiển kết quả phụ thuộc trong kiểm thử không? | Fake port cho phép mô phỏng thành công, từ chối và lỗi |
| Tương thích | Consumer hiện tại có tiếp tục hoạt động trong giai đoạn chuyển đổi không? | Kiểm thử tương thích hoặc triển khai theo giai đoạn |
| Vận hành | Có thể quan sát lỗi và khôi phục khi adapter mới gặp sự cố không? | Log, metric, trace, rollback hoặc runbook |
| Dữ liệu | Dữ liệu sau di chuyển có giữ định danh và bất biến không? | Đối chiếu số lượng, khóa, tổng kiểm tra và truy vấn nghiệp vụ |

Tiêu chí cần phù hợp với loại mục tiêu. Một thay đổi chỉ nhằm kiểm thử độc lập có thể không cần kế hoạch chuyển dữ liệu. Một lần thay cơ sở dữ liệu cần kiểm tra tính toàn vẹn dữ liệu và khả năng rollback. Đừng áp dụng cùng một danh sách kiểm tra nặng nề cho mọi công việc.

## Ghi nhận hiện trạng trước khi thay đổi

Để biết mục tiêu có đạt hay không, cần có một điểm xuất phát. Hãy ghi nhận các bằng chứng quan trọng trước khi sửa:

- Những module đang import hoặc khởi tạo thư viện bên ngoài.
- Những trường hợp sử dụng gọi trực tiếp API, truy vấn hoặc kiểu dữ liệu của phụ thuộc.
- Các luồng nghiệp vụ chính và kết quả mong đợi của chúng.
- Các kiểm thử hiện có, thời gian chạy và các phụ thuộc hạ tầng cần thiết.
- Tần suất lỗi, độ trễ hoặc chi phí vận hành nếu mục tiêu liên quan đến độ tin cậy hay hiệu năng.
- Cách triển khai, rollback và dữ liệu đang được lưu ở đâu.

Không phải mục tiêu nào cũng cần số liệu hiệu năng. Nếu lý do thay đổi là giảm phụ thuộc vào SDK, bằng chứng có thể là dependency graph và kiểm thử nghiệp vụ không cần SDK. Nếu lý do là giảm thời gian gián đoạn, cần đo thời gian triển khai, chuyển lưu lượng và khôi phục. Chọn phép đo phù hợp với vấn đề đã nêu.

## Phân biệt mục tiêu với giải pháp

Một lỗi thường gặp là viết giải pháp vào mục tiêu quá sớm, chẳng hạn “tạo ba interface, hai factory và một abstract base class”. Những chi tiết này mô tả cấu trúc dự kiến, nhưng chưa chứng minh người dùng hoặc nhóm vận hành sẽ đạt kết quả gì.

Hãy phân biệt:

| Câu mô tả | Loại | Cách đánh giá |
| --- | --- | --- |
| Có thể thay SDK gửi email mà không sửa chính sách thông báo | Mục tiêu | Kiểm tra bằng adapter mới và kiểm thử nghiệp vụ |
| Tạo `EmailServiceInterface` với mười phương thức giống SDK | Giải pháp dự kiến | Đánh giá xem hợp đồng có phản ánh nhu cầu nghiệp vụ không |
| Có thể kiểm thử quy tắc tính phí mà không gọi API | Mục tiêu | Chạy kiểm thử với fake port và xác nhận không có network call |
| Đưa tất cả truy vấn vào một `BaseRepository` | Giải pháp dự kiến | Kiểm tra liệu nó có tạo hợp đồng hữu ích hay chỉ gom mã |
| Giữ nguyên định danh và lịch sử đơn hàng sau chuyển kho | Mục tiêu | Đối chiếu dữ liệu và chạy kiểm thử hành vi |

Có thể đề xuất giải pháp ban đầu, nhưng hãy xem đó là giả thuyết. Sau khi hiểu phụ thuộc, rủi ro và tiêu chí chấp nhận, nhóm mới quyết định có cần port, adapter, event, facade hay một thay đổi nhỏ hơn.

## Xác định phạm vi và giới hạn

Mục tiêu tốt cũng nói rõ điều gì nằm ngoài phạm vi. Nếu không, một lần thay SDK có thể bị mở rộng thành viết lại module, đổi giao diện, đổi mô hình dữ liệu và đổi cả quy trình phát hành. Điều này làm tăng rủi ro và khiến khó biết thành công đến từ thay đổi nào.

Hãy xác định:

1. **Điểm bắt đầu và kết thúc:** luồng hoặc module nào được tác động?
2. **Bên cộng tác:** consumer nào dùng hợp đồng và có thể bị ảnh hưởng?
3. **Tương thích:** có cần hỗ trợ phiên bản cũ trong thời gian chuyển tiếp không?
4. **Ràng buộc:** bảo mật, quyền truy cập, hiệu năng, độ trễ, chi phí hoặc yêu cầu vận hành nào phải giữ?
5. **Ngoài phạm vi:** phần nào chưa cần thay đổi trong lần này?

Việc ghi rõ ngoài phạm vi giúp nhóm bảo vệ mục tiêu chính và có cơ sở đánh giá yêu cầu phát sinh. Nếu phát hiện một phụ thuộc ngoài phạm vi đang chặn tiêu chí chấp nhận, hãy cập nhật phạm vi và đánh giá lại rủi ro trước khi mở rộng công việc.

## Ra quyết định khi mục tiêu đã rõ

Khi đã mô tả mục tiêu, nhóm có thể chọn mức thay đổi phù hợp:

| Tình huống | Hướng tiếp cận có thể phù hợp | Điều cần xác nhận |
| --- | --- | --- |
| Chỉ cần kiểm thử một quy tắc | Tiêm một port nhỏ hoặc truyền hàm phụ thuộc | Fake có điều khiển được kết quả cần kiểm tra không? |
| Có một SDK dễ thay đổi | Adapter quanh SDK và hợp đồng nội bộ | Hợp đồng có độc lập với kiểu dữ liệu SDK không? |
| Entity bị gắn chặt với ORM | Entity miền, repository port và mapper | Bất biến, quan hệ và transaction có được giữ không? |
| Nhiều consumer cần nhận thay đổi | API hoặc sự kiện có phiên bản và quy tắc tương thích | Consumer cũ xử lý dữ liệu mới như thế nào? |
| Chỉ có một implementation ổn định, không có nhu cầu kiểm thử riêng | Giữ cấu trúc hiện tại hoặc tạo ranh giới đơn giản | Chi phí trừu tượng có lớn hơn lợi ích dự kiến không? |

Không có một mẫu thiết kế bắt buộc cho mọi trường hợp. Chọn giải pháp nhỏ nhất đáp ứng tiêu chí chấp nhận và cho phép tiến hóa khi nhu cầu thực sự xuất hiện. Nếu một adapter không giúp đạt mục tiêu đã xác định, cần xem lại thiết kế thay vì tiếp tục thêm lớp.

## Checklist trước khi bắt đầu triển khai

Trước khi chia công việc hoặc sửa mã nguồn, hãy kiểm tra:

1. Nhóm có mô tả được vấn đề hiện tại bằng một tình huống cụ thể không?
2. Mục tiêu thuộc thay đổi triển khai, kiểm thử độc lập, thay thế thành phần hay kết hợp các loại này?
3. Phần nào phải giữ nguyên: quy tắc nghiệp vụ, hợp đồng, dữ liệu hoặc hành vi?
4. Có tiêu chí chấp nhận quan sát được và cách thu thập bằng chứng không?
5. Phạm vi, bên cộng tác, ràng buộc và ngoài phạm vi đã rõ chưa?
6. Hiện trạng có đủ thông tin để so sánh sau thay đổi không?
7. Rủi ro về dữ liệu, tương thích, vận hành và rollback đã được nhận diện chưa?
8. Giải pháp dự kiến có thực sự cần abstraction, adapter hoặc dependency injection không?

## Kết quả của bước làm rõ mục tiêu

Kết thúc bước này, nhóm nên có một mô tả ngắn gọn về bối cảnh và mục tiêu, phần cần giữ ổn định, phạm vi và các tiêu chí chấp nhận. Tài liệu có thể là nội dung trong ticket, ghi chú quyết định kiến trúc hoặc một bản kế hoạch thay đổi tùy quy mô công việc.

Khi mục tiêu được diễn đạt bằng kết quả quan sát được, nhóm có thể thiết kế ranh giới hợp tác đúng nhu cầu, chọn kiểm thử phù hợp và đánh giá liệu thành phần mới có thực sự giảm phụ thuộc hay không. Đây là nền tảng để áp dụng encapsulation, Dependency Inversion, dependency injection và kiểm thử ranh giới một cách có chủ đích, đồng thời giữ hợp đồng cộng tác rõ ràng khi triển khai thay đổi.
