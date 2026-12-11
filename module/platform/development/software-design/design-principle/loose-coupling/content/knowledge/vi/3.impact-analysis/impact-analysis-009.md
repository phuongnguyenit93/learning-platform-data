# Đánh giá điểm tập trung phụ thuộc và thành phần có phạm vi ảnh hưởng lớn

Trong một hệ thống phần mềm, có những thành phần được nhiều phần khác sử dụng hoặc phụ thuộc vào rất nhiều thành phần khác. Khi một thành phần như vậy thay đổi, lỗi hoặc công việc điều chỉnh có thể lan rộng qua nhiều module, dịch vụ và nhóm phát triển. Những vị trí tập trung nhiều phụ thuộc thường được gọi là **điểm nóng phụ thuộc** (*dependency hotspots*). Thành phần có thể gây tác động rộng khi thay đổi được xem là thành phần có **phạm vi ảnh hưởng lớn** (*large blast radius*).

Phân tích các điểm này giúp nhóm phát triển dự đoán tác động trước khi sửa mã, xác định thứ tự kiểm thử và chọn nơi cần cải thiện ranh giới. Mục tiêu của thiết kế liên kết lỏng là giảm phụ thuộc không cần thiết, giữ hợp đồng cộng tác rõ ràng và hạn chế tác động dây chuyền khi chi tiết triển khai thay đổi.

Sau bài học, người học có thể lập bản đồ phụ thuộc, nhận diện thành phần có nhiều bên sử dụng hoặc nhiều phụ thuộc đầu ra, đánh giá phạm vi ảnh hưởng của một thay đổi và ưu tiên biện pháp giảm rủi ro bằng encapsulation, Dependency Inversion, Dependency Injection và kiểm thử ranh giới.

## 1. Điểm tập trung phụ thuộc và phạm vi ảnh hưởng

Một **điểm tập trung phụ thuộc** là module, thư viện, dịch vụ, schema hoặc hợp đồng nằm trên nhiều đường phụ thuộc của hệ thống. Nó có thể được nhiều thành phần gọi, hoặc bản thân nó cần phối hợp với nhiều thành phần khác.

**Phạm vi ảnh hưởng** là tập hợp những thành phần, luồng nghiệp vụ, dữ liệu, môi trường hoặc nhóm vận hành có thể bị tác động khi một thành phần thay đổi hoặc gặp sự cố. Phạm vi này có thể lớn hơn danh sách các module gọi trực tiếp vì phụ thuộc thường lan truyền qua nhiều tầng.

Ví dụ, `PricingService` được `CheckoutService`, `SubscriptionService` và `PromotionService` sử dụng. Nếu thay đổi quy tắc làm tròn giá, cả ba consumer có thể bị ảnh hưởng. Nếu `CheckoutService` lại được ứng dụng web, ứng dụng di động và tiến trình xử lý đơn hàng gọi, một lỗi ở `PricingService` có thể tiếp tục lan đến nhiều kênh bán hàng.

Điểm nóng phụ thuộc không mặc nhiên là thiết kế sai. Một thư viện chuẩn hoặc một dịch vụ định danh dùng chung có thể được nhiều thành phần sử dụng vì nó cung cấp một năng lực nền tảng ổn định. Điều cần đánh giá là mức độ phụ thuộc có phù hợp với vai trò của thành phần, hợp đồng có ổn định không và nhóm có kiểm soát được tác động khi thay đổi hay không.

## 2. Đọc đồ thị phụ thuộc

Có thể biểu diễn hệ thống bằng một đồ thị có hướng:

- Mỗi nút đại diện cho một module, thư viện, dịch vụ, schema hoặc thành phần triển khai.
- Mỗi cạnh `A → B` biểu thị A phụ thuộc vào B, chẳng hạn gọi API, import thư viện, đọc schema hoặc cần một hợp đồng do B cung cấp.
- Cạnh nên ghi loại phụ thuộc nếu có thể: lúc biên dịch, lúc chạy, dữ liệu, triển khai hoặc vận hành.

Ví dụ:

```mermaid
flowchart LR
    Web[Web App] --> Checkout[Checkout Service]
    Mobile[Mobile App] --> Checkout
    Worker[Order Worker] --> Checkout
    Checkout --> Pricing[Pricing Service]
    Checkout --> Inventory[Inventory Service]
    Subscription[Subscription Service] --> Pricing
    Promotion[Promotion Service] --> Pricing
```

Trong sơ đồ, `Pricing Service` có nhiều thành phần phụ thuộc vào nó. `Checkout Service` lại phụ thuộc vào nhiều dịch vụ khác và được nhiều kênh sử dụng. Cả hai có thể cần được chú ý khi phân tích thay đổi, nhưng lý do và cách giảm rủi ro sẽ khác nhau.

Đồ thị hữu ích nhất khi thể hiện được phụ thuộc thực tế. Không nên chỉ dựa vào sơ đồ kiến trúc cũ nếu mã nguồn, cấu hình triển khai hoặc lưu lượng runtime cho thấy quan hệ đã thay đổi.

## 3. Những chỉ dấu giúp nhận diện điểm nóng

### 3.1. Fan-in: số lượng thành phần phụ thuộc vào một thành phần

**Fan-in** của một thành phần là số lượng thành phần khác có phụ thuộc trực tiếp vào nó. Fan-in cao cho thấy thành phần có nhiều consumer và thay đổi ở đó cần xem xét nhiều bên sử dụng.

Ví dụ, nếu 18 module import `SharedDateUtils`, việc đổi cách xử lý múi giờ có thể tác động đến nhiều luồng nghiệp vụ. Con số 18 là tín hiệu để điều tra, không phải kết luận rằng thư viện cần bị tách hoặc thay thế ngay.

Fan-in cao đặc biệt đáng chú ý khi hợp đồng không ổn định, thành phần thay đổi thường xuyên hoặc các consumer sử dụng những phần khác nhau của API mà không có kiểm thử hợp đồng.

### 3.2. Fan-out: số lượng thành phần mà một thành phần phụ thuộc vào

**Fan-out** là số lượng thành phần mà một thành phần phụ thuộc trực tiếp vào. Fan-out cao thường làm tăng độ phức tạp khi xây dựng, kiểm thử, triển khai và xử lý lỗi.

Ví dụ, `CheckoutService` trực tiếp gọi dịch vụ giá, tồn kho, khách hàng, vận chuyển, khuyến mãi, thuế và thông báo. Một thay đổi trong quy trình checkout có thể cần hiểu nhiều hợp đồng và nhiều trường hợp lỗi. Nếu các phụ thuộc này không được tổ chức qua những cổng nghiệp vụ rõ ràng, logic điều phối dễ bị gắn với chi tiết của từng dịch vụ.

### 3.3. Phụ thuộc gián tiếp và độ sâu lan truyền

Một thành phần có thể không được nhiều module gọi trực tiếp nhưng vẫn nằm trên nhiều đường phụ thuộc gián tiếp. Ví dụ, `CurrencyConfig` được `PricingService` sử dụng; `PricingService` được `CheckoutService` sử dụng; và `CheckoutService` được nhiều kênh bán hàng gọi. Thay đổi cấu hình tiền tệ có thể lan qua toàn bộ chuỗi.

Khi phân tích, cần xem cả các nút có thể tiếp cận qua nhiều cạnh, không chỉ đếm cạnh trực tiếp. Đồng thời phải tránh giả định rằng mọi đường đi đều gây tác động như nhau: một consumer có thể chỉ dùng một chức năng độc lập, trong khi consumer khác dựa vào hành vi thay đổi.

### 3.4. Độ quan trọng của nghiệp vụ và khả năng phục hồi

Một thành phần có ít consumer vẫn có thể có phạm vi ảnh hưởng lớn nếu nó xử lý xác thực, thanh toán, định tuyến hoặc dữ liệu cốt lõi. Mức độ quan trọng còn phụ thuộc vào thời gian gián đoạn có thể chấp nhận, khả năng chuyển sang phương án dự phòng và việc có thể khôi phục dữ liệu hay không.

Do đó, không thể xếp hạng rủi ro chỉ bằng fan-in hoặc fan-out. Cần kết hợp số lượng phụ thuộc với mức quan trọng của luồng nghiệp vụ, mức độ thay đổi và khả năng phát hiện, cô lập, khôi phục lỗi.

## 4. Ví dụ: đánh giá một thay đổi tại PricingService

Giả sử hệ thống có ba consumer trực tiếp của `PricingService`:

| Consumer | Chức năng sử dụng | Hậu quả nếu kết quả giá sai |
|---|---|---|
| `CheckoutService` | Tính tổng tiền đơn hàng | Khách bị tính sai tiền hoặc không thể đặt hàng |
| `SubscriptionService` | Tính phí gia hạn | Thu phí định kỳ sai hoặc bỏ lỡ kỳ thu |
| `PromotionService` | Kiểm tra điều kiện khuyến mãi | Áp dụng ưu đãi sai |

Nhóm muốn đổi cách làm tròn từ làm tròn ở từng dòng hàng sang làm tròn trên tổng đơn. Đây là thay đổi có thể tác động đến cả ba consumer, dù chữ ký API không đổi. Nếu chỉ kiểm tra `PricingService` bằng unit test, nhóm có thể bỏ sót giả định riêng của từng consumer.

Một phân tích tác động tốt sẽ:

1. Xác định các endpoint hoặc thao tác bị thay đổi và các consumer gọi chúng.
2. Kiểm tra consumer sử dụng kết quả giá ở bước nào và có giả định về cách làm tròn hay không.
3. Xác định luồng nghiệp vụ, dữ liệu và báo cáo chịu ảnh hưởng.
4. Chọn kiểm thử hợp đồng và kiểm thử tích hợp cho từng loại consumer.
5. Lập kế hoạch triển khai, quan sát chỉ số sai lệch và cách quay lại hành vi cũ nếu cần.

Phân tích này giúp nhóm phân biệt thay đổi có vẻ nhỏ trong một hàm với thay đổi có ý nghĩa rộng trong hợp đồng nghiệp vụ.

## 5. Đánh giá phạm vi ảnh hưởng theo nhiều chiều

Khi xem xét một điểm nóng, hãy đánh giá tối thiểu các chiều sau:

| Chiều đánh giá | Câu hỏi cần trả lời | Bằng chứng có thể thu thập |
|---|---|---|
| Phụ thuộc mã nguồn | Bao nhiêu module import hoặc gọi thành phần này? | Dependency graph, import, build manifest, call site |
| Phụ thuộc runtime | Dịch vụ hoặc tiến trình nào gọi nó khi chạy? | Trace, access log, service map, metric |
| Phụ thuộc dữ liệu | Thành phần nào đọc/ghi schema hoặc sự kiện do nó sở hữu? | Truy vấn, migration, event schema, data lineage |
| Phụ thuộc triển khai | Thành phần nào phải nâng cấp hoặc phát hành cùng nhau? | Release manifest, version matrix, deployment pipeline |
| Nghiệp vụ | Luồng nào bị gián đoạn hoặc sai kết quả nếu thành phần lỗi? | Sơ đồ quy trình, chủ sở hữu nghiệp vụ, phân loại mức độ quan trọng |
| Vận hành | Có thể phát hiện, cô lập và khôi phục sự cố không? | Alert, runbook, cơ chế retry, fallback, backup và rollback |

Không phải nguồn dữ liệu nào cũng có sẵn. Nếu chỉ có mã nguồn, hãy ghi rõ những phụ thuộc runtime hoặc dữ liệu chưa xác minh để tránh kết luận quá mức.

## 6. Ưu tiên rủi ro thay vì chỉ đếm phụ thuộc

Một cách thực tế là đánh giá từng thành phần theo một số tiêu chí định tính hoặc theo thang điểm thống nhất trong nhóm:

- **Mức độ lan truyền:** số consumer trực tiếp và gián tiếp, số luồng nghiệp vụ liên quan.
- **Độ nhạy của hợp đồng:** API hoặc schema thay đổi thường xuyên đến đâu; có phụ thuộc vào chi tiết triển khai không?
- **Mức quan trọng:** lỗi có gây mất dữ liệu, sai tiền, gián đoạn chức năng cốt lõi hoặc vi phạm cam kết dịch vụ không?
- **Khả năng phát hiện:** kiểm thử, log, metric và cảnh báo có phát hiện sai lệch sớm không?
- **Khả năng phục hồi:** có thể rollback, chuyển hướng, retry an toàn hoặc khôi phục dữ liệu không?

Ví dụ về cách ghi nhận đánh giá:

| Thành phần | Fan-in / Fan-out | Mức quan trọng | Hợp đồng và kiểm thử | Ưu tiên xem xét |
|---|---|---|---|---|
| `PricingService` | Cao / Trung bình | Cao | Có nhiều consumer; thiếu kiểm thử cách làm tròn | Cao |
| `ReportFormatter` | Trung bình / Thấp | Thấp | API ổn định; có unit test | Thấp |
| `CheckoutService` | Cao / Cao | Cao | Nhiều tích hợp và luồng lỗi | Cao |

Các nhãn cao, trung bình và thấp trong bảng chỉ là ví dụ minh họa. Nhóm cần thống nhất tiêu chí và dùng cùng cách đánh giá giữa các thành phần. Không nên cộng các điểm tùy ý thành một con số chính xác giả tạo khi dữ liệu chưa đủ.

Một điểm nóng có fan-in cao nhưng hợp đồng ổn định, có kiểm thử tương thích tốt và ít thay đổi có thể ít rủi ro hơn một thành phần fan-in vừa phải nhưng thường xuyên thay đổi cấu trúc nội bộ và không có kiểm thử consumer.

## 7. Quy trình phân tích tác động trước khi sửa đổi

### Bước 1: Mô tả thay đổi thật cụ thể

Ghi rõ thành phần, thao tác, trường dữ liệu, quy tắc hoặc cấu hình sẽ thay đổi. Phân biệt thay đổi chữ ký với thay đổi ngữ nghĩa. Một API giữ nguyên kiểu trả về nhưng thay quy tắc tính toán vẫn có thể làm consumer sai.

### Bước 2: Lập danh sách phụ thuộc trực tiếp

Tìm các nơi gọi, import, đăng ký sự kiện, truy vấn schema hoặc sử dụng thư viện. Ghi lại mục đích sử dụng của từng consumer thay vì chỉ lưu tên.

### Bước 3: Mở rộng đến phụ thuộc gián tiếp

Theo đồ thị để tìm các luồng nghiệp vụ và thành phần phía sau consumer. Xác định những nơi có thể nhận dữ liệu sai, dừng xử lý hoặc phát hành không tương thích.

### Bước 4: Xác minh bằng dữ liệu runtime và chủ sở hữu

Đối chiếu mã nguồn với trace, log, metric, cấu hình triển khai và trao đổi với chủ sở hữu module. Mã nguồn có thể chứa một consumer cũ không còn hoạt động; ngược lại, consumer động hoặc tích hợp bên ngoài có thể không xuất hiện trong tìm kiếm tĩnh.

### Bước 5: Chọn kiểm thử tương ứng với rủi ro

Thành phần có nhiều consumer cần kiểm thử hợp đồng với các nhóm consumer đại diện hoặc toàn bộ consumer quan trọng. Thay đổi dữ liệu cần kiểm thử migration. Thay đổi luồng nghiệp vụ cốt lõi cần kiểm thử tích hợp và các trường hợp lỗi.

### Bước 6: Chuẩn bị triển khai và khôi phục

Xác định thứ tự phát hành nếu có phụ thuộc phiên bản, điều kiện theo dõi sau triển khai, ngưỡng dừng và cách rollback. Với thay đổi không tương thích, ưu tiên chiến lược mở rộng trước, chuyển consumer, rồi mới loại bỏ hợp đồng cũ.

## 8. Giảm rủi ro tại điểm nóng phụ thuộc

### 8.1. Giữ hợp đồng nhỏ và ổn định

Chỉ công khai những thao tác và dữ liệu consumer cần. Tránh để một module truy cập trực tiếp trường nội bộ, cấu trúc collection hoặc schema do module khác sở hữu. Thành phần sở hữu dữ liệu phải kiểm soát các bất biến và cung cấp hành vi qua API có ý nghĩa.

### 8.2. Dùng encapsulation để tập trung quy tắc

Nếu nhiều consumer tự tính toán hoặc cập nhật cùng một trạng thái, hãy chuyển quy tắc về thành phần sở hữu trạng thái. Ví dụ, mọi consumer yêu cầu `PricingService.calculateTotal(...)` thay vì tự thực hiện quy tắc chiết khấu và làm tròn. Điều này giảm sự phân tán quy tắc và tạo một nơi rõ ràng để kiểm thử.

### 8.3. Áp dụng Dependency Inversion

Module nghiệp vụ cấp cao nên phụ thuộc vào abstraction phản ánh nhu cầu của nó. Chi tiết hạ tầng như SDK, cơ sở dữ liệu hoặc HTTP client triển khai abstraction đó. Cách tổ chức này giới hạn tác động khi thay đổi công nghệ hoặc nhà cung cấp.

### 8.4. Dùng Dependency Injection để thay thế implementation

Truyền implementation qua constructor hoặc cơ chế cấu hình giúp chọn adapter phù hợp theo môi trường. Trong kiểm thử, có thể thay adapter thật bằng fake để xác minh hành vi của consumer. Việc tiêm một lớp cụ thể mà không có hợp đồng ổn định không tự làm giảm liên kết.

### 8.5. Thiết lập kiểm thử ranh giới

Kết hợp unit test cho quy tắc nội bộ, contract test cho tương tác giữa consumer và provider, integration test cho các luồng quan trọng và kiểm thử tương thích phiên bản khi phát hành độc lập. Kiểm thử cần tập trung vào điều consumer được phép dựa vào, không khóa vào chi tiết riêng của implementation.

### 8.6. Tách trách nhiệm khi có lý do thực tế

Nếu một module có nhiều nhóm lý do thay đổi khác nhau hoặc phải phục vụ những consumer có nhu cầu rất khác biệt, hãy xem xét tách API, adapter hoặc module theo trách nhiệm. Chỉ tách khi ranh giới sở hữu, dữ liệu và hợp đồng đủ rõ. Chia một thành phần lớn thành nhiều dịch vụ nhỏ nhưng vẫn chia sẻ schema và phụ thuộc triển khai có thể làm đồ thị phức tạp hơn.

## 9. Ví dụ: tạo cổng nghiệp vụ quanh điểm nóng

Giả sử nhiều module đang gọi trực tiếp SDK của nhà cung cấp giá:

```java
class CheckoutService {
    private final VendorPricingSdk sdk;

    CheckoutService(VendorPricingSdk sdk) {
        this.sdk = sdk;
    }

    Money total(Order order) {
        VendorPriceResponse response = sdk.calculate(order.toVendorRequest());
        return new Money(response.amount(), response.currencyCode());
    }
}
```

Nếu `SubscriptionService` và `PromotionService` cũng phụ thuộc trực tiếp vào SDK, thay đổi SDK có thể tác động đồng thời đến nhiều module. Có thể đặt một abstraction theo nhu cầu nghiệp vụ:

```java
interface PricingPort {
    Money calculateTotal(OrderPricingInput input);
}

class CheckoutService {
    private final PricingPort pricing;

    CheckoutService(PricingPort pricing) {
        this.pricing = pricing;
    }

    Money total(Order order) {
        return pricing.calculateTotal(OrderPricingInput.from(order));
    }
}

class VendorPricingAdapter implements PricingPort {
    private final VendorPricingSdk sdk;

    VendorPricingAdapter(VendorPricingSdk sdk) {
        this.sdk = sdk;
    }

    @Override
    public Money calculateTotal(OrderPricingInput input) {
        VendorPriceResponse response = sdk.calculate(toVendorRequest(input));
        return new Money(response.amount(), response.currencyCode());
    }
}
```

Các module nghiệp vụ có thể phụ thuộc vào `PricingPort`, còn adapter chịu trách nhiệm chuyển đổi kiểu dữ liệu của nhà cung cấp. Hợp đồng chung vẫn cần được thiết kế theo nhu cầu thật của từng consumer. Nếu subscription có quy tắc định giá khác checkout, không nên ép hai bên dùng một API quá rộng chỉ để tạo cảm giác dùng chung.

Sau thay đổi, nhóm cần kiểm thử adapter với SDK thật hoặc sandbox, kiểm thử contract của `PricingPort` và xác nhận các consumer không còn import SDK trực tiếp. Như vậy, một thay đổi của nhà cung cấp được giới hạn gần adapter hơn.

## 10. Theo dõi điểm nóng theo thời gian

Đồ thị phụ thuộc thay đổi khi nhóm thêm module, chuyển dịch vụ hoặc ngừng sử dụng API. Nên cập nhật phân tích khi có thay đổi kiến trúc đáng kể và trong quá trình chuẩn bị các thay đổi có rủi ro cao.

Một số tín hiệu có thể theo dõi:

- Số lượng consumer trực tiếp của API hoặc thư viện quan trọng.
- Số consumer còn dùng phiên bản API cũ.
- Tần suất thay đổi hợp đồng và số lần thay đổi gây lỗi tương thích.
- Tỷ lệ kiểm thử hợp đồng và kết quả kiểm thử với provider mới.
- Số sự cố lan sang nhiều module và thời gian khôi phục.
- Số lần phải phối hợp phát hành nhiều thành phần cho một thay đổi.

Các chỉ số này nên phục vụ quyết định kỹ thuật. Không nên đặt mục tiêu giảm fan-in bằng mọi giá hoặc dùng số lượng module làm thước đo chất lượng. Một abstraction ổn định được nhiều consumer sử dụng có thể là thiết kế tốt.

## 11. Checklist đánh giá

Trước khi thay đổi một thành phần có nhiều phụ thuộc, hãy kiểm tra:

- Đã xác định consumer trực tiếp và các luồng nghiệp vụ phụ thuộc gián tiếp chưa?
- Đã phân biệt phụ thuộc mã nguồn, runtime, dữ liệu và triển khai chưa?
- Đã xác minh những consumer nào thực sự đang hoạt động chưa?
- Hợp đồng công khai có ổn định và đủ nhỏ cho nhu cầu của consumer không?
- Thành phần có đang để lộ trạng thái hoặc chi tiết triển khai cho bên khác không?
- Đã chọn unit test, contract test, integration test và kiểm thử migration phù hợp chưa?
- Đã xác định điều kiện theo dõi, rollback và chủ sở hữu xử lý sự cố chưa?

Nếu chưa trả lời được các câu hỏi quan trọng, hãy ghi rõ phần chưa biết và thu thập bằng chứng trước khi mở rộng phạm vi thay đổi.

## Kết luận

Điểm nóng phụ thuộc là nơi nhiều quan hệ phụ thuộc hội tụ; thành phần có phạm vi ảnh hưởng lớn có thể truyền tác động qua nhiều module và luồng nghiệp vụ. Fan-in, fan-out, phụ thuộc gián tiếp, mức quan trọng của nghiệp vụ và khả năng phục hồi là những tín hiệu cần xem xét cùng nhau. Bằng cách lập đồ thị phụ thuộc, xác minh bằng dữ liệu runtime, đánh giá rủi ro, giữ hợp đồng ổn định, áp dụng encapsulation, Dependency Inversion, Dependency Injection và kiểm thử ranh giới, nhóm có thể giới hạn tác động dây chuyền và cải thiện khả năng bảo trì của hệ thống.
