# Giảm giao tiếp quá vụn bằng thay đổi ranh giới và hợp đồng

Một trang hiển thị sản phẩm có thể gọi dịch vụ Catalog để lấy tên, gọi Pricing để lấy giá, gọi Inventory để lấy số lượng, gọi Promotion để kiểm tra ưu đãi và gọi Review để lấy điểm đánh giá. Nếu mỗi sản phẩm lại tạo thêm một nhóm lời gọi tương tự, một màn hình đơn giản có thể phát sinh hàng chục hoặc hàng trăm lượt giao tiếp giữa các thành phần.

Kiểu tương tác này thường được gọi là **chatty communication**: consumer phải gửi nhiều lời gọi nhỏ để hoàn thành một nhu cầu nghiệp vụ hoặc một tác vụ hiển thị. Khi các lời gọi đi qua mạng hoặc qua ranh giới module có chi phí cao, hệ thống phải trả thêm latency, serialization, xác thực, điều phối, xử lý lỗi và tải vận hành.

Cách giải quyết không đơn giản là gộp mọi thứ vào một API thật lớn. Cần xem lại ranh giới và hợp đồng: consumer thực sự cần hoàn thành việc gì, dữ liệu nào thuộc cùng một năng lực, thao tác nào cần được thực hiện cùng nhau và cam kết nào phải giữ. Một hợp đồng có mức độ hạt phù hợp có thể giảm số lượt giao tiếp mà vẫn giữ quyền sở hữu dữ liệu và logic ở đúng thành phần.

## 1. Giao tiếp quá vụn là gì?

Giao tiếp quá vụn xảy ra khi một consumer cần nhiều lần gọi để hoàn thành một tác vụ mà có thể được biểu đạt bằng một hợp đồng cộng tác có ý nghĩa hơn.

Ví dụ, màn hình danh sách sản phẩm cần hiển thị tên, giá, tình trạng còn hàng và điểm đánh giá. Một cách triển khai là:

~~~ts
const product = await catalog.getProduct(productId);
const price = await pricing.getPrice(productId);
const stock = await inventory.getAvailability(productId);
const rating = await reviews.getRating(productId);
~~~

Với một sản phẩm, bốn lời gọi có thể chấp nhận được. Nhưng nếu màn hình cần 30 sản phẩm và consumer gọi lần lượt bốn dịch vụ cho từng sản phẩm, số lượt giao tiếp có thể tăng lên 120. Nếu một số lời gọi tuần tự phụ thuộc kết quả của lời gọi trước, thời gian chờ còn cộng dồn.

Vấn đề không chỉ là số lượng request. Một API có nhiều phương thức nhỏ có thể phù hợp nếu các lời gọi ở cùng tiến trình, chi phí thấp và ranh giới nghiệp vụ rõ. Ngược lại, một API duy nhất cũng có thể gây coupling nếu nó trả về object khổng lồ, buộc consumer hiểu dữ liệu nội bộ hoặc gộp các quyết định thuộc nhiều owner.

Cần đánh giá mức độ hạt theo:
- Nhu cầu mà consumer đang cố hoàn thành.
- Chi phí của mỗi lượt giao tiếp.
- Số consumer và cách họ sử dụng dữ liệu.
- Ranh giới quyền sở hữu và bất biến nghiệp vụ.
- Tần suất thay đổi của các trường dữ liệu.
- Mức độ độc lập cần có giữa các thành phần.

## 2. Vì sao nhiều lời gọi nhỏ gây chi phí?

Mỗi lời gọi qua mạng có thể bao gồm thời gian định tuyến, xác thực, mã hóa, giải mã, xử lý ở provider và trả kết quả. Dù mỗi lời gọi chỉ mất vài mili giây, nhiều lượt gọi có thể làm tăng latency đầu cuối.

Các chi phí thường gặp:

**Latency cộng dồn.** Nếu các lời gọi phải thực hiện tuần tự, tổng thời gian có thể gần bằng tổng thời gian của từng lời gọi. Nếu có thể thực hiện song song, thời gian có thể giảm nhưng vẫn chịu độ trễ của lời gọi chậm nhất và chi phí điều phối.

**Network overhead.** Mỗi request có header, metadata, TLS hoặc chi phí giao thức. Nhiều request nhỏ có thể truyền ít dữ liệu nghiệp vụ nhưng tạo nhiều overhead.

**Serialization và parsing.** Mỗi request/response phải chuyển đổi giữa dạng dữ liệu trong tiến trình và dạng truyền tải.

**Tăng điểm thất bại.** Một tác vụ phụ thuộc vào nhiều dịch vụ hơn sẽ có nhiều cơ hội gặp timeout, lỗi mạng hoặc giới hạn tải. Nếu tất cả kết quả đều bắt buộc, khả năng hoàn tất có thể giảm khi số dependency tăng.

**Tăng độ phức tạp của consumer.** Consumer phải ghép dữ liệu, xử lý lỗi từng phần, quyết định retry, giữ thứ tự và xử lý trường hợp dữ liệu đến từ các thời điểm khác nhau.

**Tải và chi phí vận hành.** Nhiều request làm tăng log, trace, metric, xác thực và công việc cho provider. Các dịch vụ có thể phải xử lý nhiều request nhỏ thay vì một request có ý nghĩa nghiệp vụ.

Bảng sau minh họa sự khác biệt về cách giao tiếp:

| Cách gọi | Số lượt giao tiếp cho một trang 30 sản phẩm | Đặc điểm |
|---|---:|---|
| Gọi 4 dịch vụ cho từng sản phẩm | 120 | Dễ tạo N+1 và chi phí mạng cao |
| Gọi API bulk cho từng dịch vụ | 4 | Mỗi owner trả dữ liệu cho danh sách ID |
| Gọi một query phục vụ màn hình | 1 | Có thể tổng hợp qua read model hoặc query service |
| Truy vấn database dùng chung trực tiếp | Có thể 1 | Ít request nhưng phá ranh giới ownership nếu consumer đọc bảng nội bộ |

Số lượt gọi thấp không tự động đồng nghĩa với thiết kế tốt. Cần cân bằng chi phí giao tiếp với tính rõ ràng của hợp đồng và quyền sở hữu.

## 3. Nhận diện N+1 và lời gọi tuần tự không cần thiết

Một dấu hiệu phổ biến là mô hình N+1: consumer lấy danh sách bằng một lời gọi, sau đó gọi thêm một lần cho mỗi phần tử.

Ví dụ:

~~~ts
const products = await catalog.listProducts();

const cards = [];
for (const product of products) {
  const price = await pricing.getPrice(product.id);
  cards.push({ ...product, price });
}
~~~

Nếu danh sách có N sản phẩm, consumer thực hiện một lời gọi lấy danh sách và N lời gọi lấy giá. Nếu tiếp tục lấy tồn kho và đánh giá theo từng sản phẩm, số lượt gọi tăng thêm.

Một biến thể khác là gọi tuần tự dù các thao tác độc lập:

~~~ts
const product = await catalog.getProduct(productId);
const price = await pricing.getPrice(productId);
const stock = await inventory.getAvailability(productId);
~~~

Nếu ba thao tác không phụ thuộc nhau, có thể chạy song song:

~~~ts
const [product, price, stock] = await Promise.all([
  catalog.getProduct(productId),
  pricing.getPrice(productId),
  inventory.getAvailability(productId)
]);
~~~

Cách này giảm thời gian chờ tuần tự nhưng không giảm số request, không loại bỏ coupling với ba dịch vụ và không giải quyết N+1 khi có nhiều sản phẩm. Đây có thể là bước tối ưu hợp lý trong ngắn hạn, nhưng cần đánh giá lại hợp đồng nếu consumer thường xuyên phải phối hợp cùng một tập dữ liệu.

## 4. Thay đổi hợp đồng từ truy vấn từng phần tử sang bulk query

Nếu một consumer thường xuyên cần cùng một loại dữ liệu cho nhiều ID, provider có thể công bố hợp đồng truy vấn theo lô.

Thay vì:

~~~ts
interface PricingQueries {
  getPrice(productId: string): Promise<Price>;
}
~~~

Có thể cung cấp:

~~~ts
type PriceQueryItem = Readonly<{
  productId: string;
}>;

type PriceResult = Readonly<{
  productId: string;
  amountMinor: number;
  currency: string;
}>;

interface PricingQueries {
  getPrices(
    items: readonly PriceQueryItem[]
  ): Promise<readonly PriceResult[]>;
}
~~~

Consumer gửi một yêu cầu cho danh sách:

~~~ts
const prices = await pricing.getPrices(
  products.map(product => ({ productId: product.id }))
);
~~~

Hợp đồng bulk cần quy định:
- Kết quả có giữ một phần tử cho mọi ID được yêu cầu không?
- ID không tồn tại được biểu diễn bằng kết quả thiếu, null hay lỗi riêng?
- Thứ tự kết quả có giống thứ tự đầu vào không?
- Có giới hạn số phần tử mỗi request không?
- Một phần tử lỗi có làm hỏng toàn bộ batch không?
- Provider có thể trả kết quả từ nhiều shard hoặc nguồn dữ liệu khác nhau không?
- Consumer có cần version hoặc timestamp để biết dữ liệu được đọc tại thời điểm nào không?

Không nên giả định thứ tự kết quả luôn khớp đầu vào nếu hợp đồng không nói rõ. Consumer nên ghép theo định danh ổn định.

Ví dụ kết quả có trạng thái theo từng phần tử:

~~~ts
type PriceLookupResult =
  | Readonly<{
      productId: string;
      status: "found";
      price: PriceResult;
    }>
  | Readonly<{
      productId: string;
      status: "not-found";
    }>;

interface PricingQueries {
  getPrices(
    productIds: readonly string[]
  ): Promise<readonly PriceLookupResult[]>;
}
~~~

Cách này làm rõ lỗi theo từng phần tử và tránh bắt consumer suy luận từ một danh sách thiếu phần tử.

## 5. Gộp thao tác theo nhu cầu nghiệp vụ

Một số trường hợp không chỉ cần đọc nhiều ID mà cần thực hiện một hành động trên một tập dữ liệu với cùng một ý định nghiệp vụ.

Ví dụ, consumer cần giữ nhiều mặt hàng cho một đơn hàng. Nếu gọi reserve riêng cho từng mặt hàng, một số mặt hàng có thể được giữ thành công trong khi mặt hàng khác thất bại. Consumer phải tự phối hợp giải phóng các phần đã giữ và xử lý trạng thái một phần.

Có thể công bố một command ở mức nghiệp vụ:

~~~ts
type ReserveOrderItems = Readonly<{
  orderId: string;
  items: readonly Readonly<{
    productId: string;
    quantity: number;
  }>[];
  idempotencyKey: string;
}>;

type ReserveOrderResult =
  | Readonly<{
      status: "reserved";
      reservationId: string;
      expiresAt: string;
    }>
  | Readonly<{
      status: "rejected";
      reason: "insufficient-stock" | "invalid-items";
    }>;

interface InventoryCommands {
  reserveForOrder(
    command: ReserveOrderItems
  ): Promise<ReserveOrderResult>;
}
~~~

Inventory có thể kiểm tra toàn bộ danh sách và thực hiện quyết định giữ hàng theo quy tắc của mình. Hợp đồng cần nêu rõ tính nguyên tử: hoặc giữ toàn bộ mặt hàng, hoặc không giữ mặt hàng nào; hoặc có thể giữ một phần và trả chi tiết từng phần.

Một command có ý nghĩa nghiệp vụ giúp consumer không phải biết cách Inventory phân bổ theo kho, khóa bản ghi hoặc bù trừ các mặt hàng đã giữ. Nó giảm giao tiếp và giữ quyết định ở owner.

Không nên gộp các thao tác chỉ vì chúng được gọi gần nhau. Nếu hai hành động có owner, vòng đời hoặc ngữ nghĩa độc lập, một command tổng hợp có thể tạo coupling mới và làm việc thay đổi một phần buộc phải sửa toàn bộ hợp đồng.

## 6. Tạo query phục vụ nhu cầu đọc mà không làm lộ dữ liệu nội bộ

Một màn hình có thể cần dữ liệu từ nhiều owner: tên sản phẩm từ Catalog, giá từ Pricing, tồn kho từ Inventory và điểm đánh giá từ Reviews. Không nên yêu cầu consumer tự truy vấn bảng của từng owner hoặc hiểu schema của từng dịch vụ.

Một lựa chọn là tạo query service hoặc read model phục vụ nhu cầu đọc cụ thể:

~~~ts
type ProductCard = Readonly<{
  productId: string;
  name: string;
  priceMinor: number;
  currency: string;
  availability: "available" | "limited" | "unavailable";
  rating: number | null;
}>;

interface ProductListingQueries {
  getCards(
    productIds: readonly string[]
  ): Promise<readonly ProductCard[]>;
}
~~~

ProductListingQueries có thể lấy dữ liệu qua API công khai của các owner, hoặc đọc một read model đã được cập nhật bằng event. Consumer chỉ phụ thuộc vào hợp đồng ProductCard.

Mô hình này có một số lợi ích:
- Hợp đồng phản ánh nhu cầu thực tế của màn hình hoặc use case.
- Consumer không phải điều phối nhiều lời gọi nhỏ.
- Các owner vẫn giữ quyền sở hữu dữ liệu nguồn và logic ghi.
- Query service có thể tối ưu cache, batch và projection.
- Có thể thay cách tổng hợp dữ liệu mà không thay consumer nếu hợp đồng vẫn giữ nguyên.

Cần làm rõ độ mới của dữ liệu. Nếu read model cập nhật bất đồng bộ, giá hoặc tồn kho có thể trễ so với nguồn. Hợp đồng nên công bố timestamp, version hoặc mức nhất quán khi điều đó ảnh hưởng quyết định của consumer.

Không nên tạo một query service tổng hợp mọi dữ liệu cho mọi màn hình. Hãy thiết kế theo nhu cầu đọc có ý nghĩa và giữ phạm vi đủ nhỏ để có thể thay đổi độc lập.

## 7. Giảm số lượt gọi nhưng không tạo API khổng lồ

Một phản ứng cực đoan với giao tiếp quá vụn là tạo một endpoint trả về toàn bộ dữ liệu của hệ thống. Cách đó giảm số request nhưng có thể gây overfetching, payload lớn, hợp đồng rộng và coupling giữa nhiều miền nghiệp vụ.

Ví dụ, endpoint ProductDetails trả về:
- Thông tin sản phẩm.
- Giá của mọi thị trường.
- Toàn bộ lịch sử tồn kho.
- Tất cả đánh giá.
- Hồ sơ khách hàng.
- Chi tiết vận chuyển.
- Lịch sử khuyến mãi.
- Dữ liệu nội bộ của nhà cung cấp.

Consumer chỉ cần tên, giá hiện tại và trạng thái còn hàng. Hợp đồng khổng lồ buộc provider giữ ổn định nhiều trường mà consumer không sử dụng, đồng thời có thể làm lộ dữ liệu nhạy cảm.

Một hợp đồng phù hợp nên:
- Trả đúng dữ liệu cần cho một tác vụ hoặc màn hình.
- Có giới hạn kích thước và khả năng phân trang.
- Tách dữ liệu có quyền sở hữu hoặc vòng đời khác nhau khi cần.
- Không trả entity nội bộ hoặc object ORM.
- Không gộp các command có ngữ nghĩa khác nhau chỉ để giảm số request.
- Cho phép bổ sung trường tương thích mà không buộc consumer biết mọi trường.

Mục tiêu là **độ hạt phù hợp**: ít lượt giao tiếp không cần thiết, nhưng hợp đồng vẫn có cohesion và phạm vi thay đổi rõ.

## 8. Chọn ranh giới theo năng lực và quyết định sở hữu

Khi quyết định gộp lời gọi, hãy xem dữ liệu và hành vi thuộc về ai.

Ví dụ:
- Catalog sở hữu mô tả, phân loại và vòng đời thông tin sản phẩm.
- Pricing sở hữu cách xác định giá áp dụng.
- Inventory sở hữu số lượng, reservation và phân bổ.
- Reviews sở hữu đánh giá và kiểm duyệt nội dung.

Một API tổng hợp cho màn hình có thể đọc dữ liệu từ các owner. Nhưng nó không nên trở thành nơi quyết định giá, cập nhật tồn kho và duyệt đánh giá chỉ vì các thao tác đó xuất hiện trên cùng một trang.

Phân biệt:
- **Read composition:** kết hợp dữ liệu đã được công bố để phục vụ một nhu cầu đọc.
- **Command orchestration:** điều phối các hành động có owner riêng và xử lý kết quả.
- **Ownership transfer:** chuyển quyền sở hữu năng lực hoặc dữ liệu, đây là thay đổi kiến trúc cần có chủ đích.

Nếu một thành phần phải hiểu sâu quy tắc nội bộ của nhiều owner để tổng hợp dữ liệu, ranh giới có thể đang sai. Hãy để owner cung cấp dữ liệu theo hợp đồng có ý nghĩa, hoặc xem xét lại việc phân chia năng lực.

## 9. Batch, pagination và giới hạn tải

Bulk API cần giới hạn để tránh biến một request lớn thành một vấn đề tài nguyên.

Các yếu tố cần quy định:
- Số ID tối đa mỗi batch.
- Kích thước payload tối đa.
- Timeout và deadline.
- Giới hạn concurrency.
- Cách xử lý phần tử trùng lặp.
- Cách xử lý ID không tồn tại.
- Pagination hoặc cursor cho tập dữ liệu lớn.
- Quy tắc retry và idempotency cho command.

Ví dụ, không nên gửi hàng trăm nghìn ID trong một request chỉ để giảm số lượt gọi. Có thể chia thành batch vừa phải:

~~~ts
async function loadPrices(
  productIds: readonly string[],
  batchSize: number
): Promise<PriceLookupResult[]> {
  const results: PriceLookupResult[] = [];

  for (let start = 0; start < productIds.length; start += batchSize) {
    const batch = productIds.slice(start, start + batchSize);
    const page = await pricing.getPrices(batch);
    results.push(...page);
  }

  return results;
}
~~~

Trong hệ thống cần throughput cao, có thể xử lý các batch với concurrency giới hạn thay vì tuần tự. Không nên chạy Promise.all cho số lượng không giới hạn vì có thể tạo một đợt tải lớn lên provider.

Đối với danh sách có thể thay đổi trong khi đọc, cursor pagination thường ổn định hơn offset ở một số hệ thống. Hợp đồng cần mô tả thứ tự, cursor và cách xử lý dữ liệu mới xuất hiện giữa các trang.

## 10. Đồng bộ hay bất đồng bộ?

Không phải mọi giao tiếp vụn đều cần thay bằng một request bulk đồng bộ. Một số công việc có thể được chuyển thành command hoặc event bất đồng bộ.

Ví dụ, khi một đơn hàng được xác nhận, các hệ thống khác có thể cần cập nhật báo cáo, gửi thông báo và làm mới read model. Nếu consumer gọi tuần tự ba dịch vụ trong request đặt hàng, thời gian phản hồi và khả năng hoàn tất bị phụ thuộc vào cả ba.

Có thể phát một event nghiệp vụ:

~~~ts
type OrderConfirmed = Readonly<{
  eventId: string;
  orderId: string;
  confirmedAt: string;
  version: number;
}>;

interface EventPublisher {
  publish(event: OrderConfirmed): Promise<void>;
}
~~~

Các consumer đăng ký nhận event và thực hiện phần việc của mình. Điều này giảm số lời gọi đồng bộ trong luồng chính và tách thời điểm xử lý.

Tuy nhiên, bất đồng bộ tạo các yêu cầu khác:
- Giao message có thể lặp.
- Event có thể đến trễ hoặc sai thứ tự.
- Consumer có thể tạm thời không sẵn sàng.
- Kết quả không xuất hiện ngay trên màn hình.
- Cần correlation ID, idempotency và quan sát trạng thái xử lý.
- Có thể cần transactional outbox để tránh lưu trạng thái thành công nhưng mất event.

Chỉ chuyển sang event nếu nghiệp vụ chấp nhận tính bất đồng bộ và có thể biểu đạt rõ trạng thái chờ. Nếu caller cần xác nhận ngay rằng hàng đã được giữ hoặc thanh toán đã hoàn tất, một event notification không thay thế được phản hồi đồng bộ có thẩm quyền.

## 11. Tính nhất quán và giao dịch khi gộp thao tác

Gộp nhiều thao tác vào một API có thể làm rõ tính nguyên tử, nhưng không tự tạo transaction phân tán.

Ví dụ, command ReserveOrderItems có thể bảo đảm giữ toàn bộ mặt hàng trong cùng owner Inventory. Nếu command đồng thời thu tiền ở Payment và tạo đơn ở Order, ba owner khác nhau có thể không cùng tham gia một transaction ACID.

Hãy phân biệt:
- **Atomicity trong một owner:** một thao tác bulk có thể được thực hiện trong transaction nội bộ của owner.
- **Orchestration giữa nhiều owner:** một workflow điều phối nhiều hành động và cần xử lý kết quả từng bước.
- **Saga/compensation:** quy trình phân tán có hành động bù khi bước sau thất bại.
- **Eventual consistency:** các read model hoặc consumer cập nhật sau khi event được xử lý.

Hợp đồng cần nêu rõ command hoàn tất khi nào, kết quả có thể ở trạng thái pending hay không, và cách tra cứu trạng thái sau timeout. Đừng hứa “all-or-nothing” nếu provider không thể bảo đảm điều đó.

## 12. Đo lường trước khi thay đổi

Không nên gộp API chỉ dựa vào cảm giác có quá nhiều request. Thu thập dữ liệu giúp xác định điểm nghẽn thực tế.

Các chỉ số hữu ích:

| Chỉ số | Điều cần quan sát |
|---|---|
| Request count per use case | Một tác vụ tạo bao nhiêu lượt gọi tới từng provider |
| N+1 pattern | Số request tăng tuyến tính theo số phần tử |
| p50/p95/p99 latency | Độ trễ trung vị và các trường hợp chậm |
| Sequential wait time | Phần thời gian bị cộng dồn do gọi tuần tự |
| Payload size | Gộp request có làm payload quá lớn không |
| Error/timeout rate | Nhiều dependency làm tăng xác suất thất bại thế nào |
| Provider load | Batch có giảm overhead hay tạo tải đột biến |
| Data freshness | Query tổng hợp có trả dữ liệu đủ mới không |
| Consumer count | Một hợp đồng mới có phục vụ nhiều consumer hay chỉ một màn hình |
| Change frequency | Trường và hành vi nào thay đổi thường xuyên |

Distributed tracing có thể giúp nhìn một request đầu cuối đã tạo ra bao nhiêu lời gọi con, thời gian ở mỗi provider và lời gọi nào chi phối latency. Sau thay đổi, cần so sánh cùng loại tải và cùng điều kiện để tránh kết luận từ một lần đo đơn lẻ.

## 13. Kiểm thử hợp đồng khi thay đổi độ hạt

Khi thay nhiều API nhỏ bằng bulk API hoặc query hợp nhất, cần bảo đảm consumer vẫn nhận đúng ngữ nghĩa.

Các kiểm thử nên có:

**Contract test:** xác nhận request, response, trạng thái, lỗi, pagination, giới hạn batch và ngữ nghĩa thời gian.

**Consumer test:** xác nhận màn hình hoặc use case sử dụng projection mới đúng cách, không dựa vào trường nội bộ.

**Provider test:** xác nhận bulk operation xử lý ID hợp lệ, ID thiếu, phần tử trùng, batch rỗng và giới hạn kích thước.

**Partial failure test:** xác nhận hành vi khi một phần tử lỗi hoặc một dependency phía sau không sẵn sàng.

**Idempotency test:** gửi lại command với cùng khóa và xác nhận không tạo tác dụng phụ trùng.

**Compatibility test:** bảo đảm consumer cũ vẫn hoạt động trong giai đoạn chuyển đổi nếu provider duy trì hợp đồng cũ.

Ví dụ kiểm thử bulk query:

~~~ts
it("returns a result for every requested product id", async () => {
  const result = await pricing.getPrices(["P-1", "P-2"]);

  const returnedIds = result.map(item => item.productId);

  expect(returnedIds).toContain("P-1");
  expect(returnedIds).toContain("P-2");
});
~~~

Test này chỉ kiểm tra sự hiện diện của ID. Hợp đồng thực tế cần xác định rõ liệu ID không tồn tại có trả về trạng thái not-found hay bị bỏ qua; test cần phản ánh chính sách đó.

## 14. Chuyển đổi từ giao tiếp vụn sang hợp đồng phù hợp

Có thể thực hiện theo từng bước để tránh thay đổi đồng loạt:

1. **Chọn một use case có bằng chứng:** tìm luồng có nhiều lời gọi nhỏ, N+1 hoặc latency cộng dồn.
2. **Vẽ call graph:** xác định consumer gọi ai, theo thứ tự nào, với dữ liệu nào và mục đích gì.
3. **Phân loại dữ liệu và hành động:** tách query, command, event và quyết định thuộc từng owner.
4. **Xác định nhu cầu consumer:** chọn projection hoặc thao tác nghiệp vụ mà consumer thật sự cần.
5. **Thiết kế hợp đồng mới:** quyết định bulk query, command tổng hợp, read model hoặc event.
6. **Quy định ngữ nghĩa:** partial failure, atomicity, thứ tự, freshness, pagination, timeout và idempotency.
7. **Triển khai song song:** giữ API cũ trong giai đoạn consumer chuyển đổi nếu cần.
8. **Kiểm thử và đo lường:** chạy contract tests, integration tests và đo request count, latency, payload, provider load.
9. **Chuyển consumer:** cập nhật từng consumer và theo dõi việc sử dụng API cũ.
10. **Ngừng hợp đồng cũ có kiểm soát:** chỉ loại bỏ sau khi đã xác nhận không còn consumer phụ thuộc.

Không cần tạo một endpoint tổng hợp mới cho mọi màn hình. Nếu chỉ có một lời gọi nhỏ, ổn định và không gây chi phí đáng kể, giữ nguyên có thể là lựa chọn đơn giản hơn.

## 15. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Gộp tất cả dữ liệu vào một API lớn | Overfetching, coupling và payload lớn | Tạo projection theo nhu cầu cụ thể |
| Consumer gọi từng ID theo vòng lặp | N+1 và latency tăng theo số phần tử | Bulk query hoặc batch có giới hạn |
| Gộp thao tác thuộc nhiều owner vào một lớp | Mờ quyền sở hữu và bất biến | Điều phối qua command/workflow, giữ owner riêng |
| Chạy song song mọi lời gọi không giới hạn | Tạo burst tải và làm provider quá tải | Giới hạn concurrency và batch size |
| Bulk API không định nghĩa partial failure | Consumer không biết phần nào thành công | Công bố kết quả theo phần tử hoặc atomicity rõ |
| Đổi sang event cho tác vụ cần xác nhận ngay | Caller không biết trạng thái cuối cùng | Giữ command/response cho quyết định đồng bộ |
| Gộp request nhưng trả entity nội bộ | Consumer vẫn coupling với implementation | Dùng DTO/projection có ngữ nghĩa |
| Không kiểm tra freshness của read model | Consumer có thể dùng dữ liệu cũ | Công bố timestamp/version và chính sách nhất quán |
| Chỉ đo số request | Có thể giảm request nhưng tăng payload hoặc tải provider | Đo cả latency, payload, error và provider load |
| Xóa API cũ ngay sau khi có API mới | Consumer chưa di chuyển bị hỏng | Expand–migrate–contract và deprecation |

## 16. Checklist review độ hạt giao tiếp

Khi một consumer phải gọi nhiều thành phần để hoàn thành một tác vụ, hãy hỏi:

- [ ] Có bằng chứng về N+1, latency cộng dồn hoặc overhead đáng kể không?
- [ ] Các lời gọi có cùng phục vụ một nhu cầu nghiệp vụ hoặc một projection cụ thể không?
- [ ] Có thể dùng bulk query hoặc batch mà vẫn giữ quyền sở hữu tại provider không?
- [ ] Nếu gộp command, atomicity và partial failure đã được định nghĩa chưa?
- [ ] Hợp đồng có tránh lộ entity, schema hoặc kiểu nội bộ không?
- [ ] Có giữ rõ owner của dữ liệu và quyết định nghiệp vụ không?
- [ ] Query tổng hợp có công bố freshness hoặc version khi cần không?
- [ ] Batch size, pagination, timeout và concurrency có giới hạn không?
- [ ] Event-driven có phù hợp với mức độ bất đồng bộ mà nghiệp vụ chấp nhận không?
- [ ] Có idempotency, retry và xử lý kết quả chưa xác định không?
- [ ] Contract tests bao phủ consumer và provider chưa?
- [ ] Có đo lại request count, latency, payload và tải provider sau thay đổi không?
- [ ] API mới có lộ trình chuyển đổi và deprecation cho API cũ không?

## Kết luận

Giao tiếp quá vụn làm tăng lượt gọi, latency, overhead và trách nhiệm điều phối ở consumer. Có thể giảm tình trạng này bằng bulk query, command theo ý định nghiệp vụ, projection phục vụ nhu cầu đọc hoặc event khi nghiệp vụ chấp nhận xử lý bất đồng bộ. Nhưng việc gộp lời gọi phải giữ rõ ownership, bất biến, tính nguyên tử, lỗi từng phần và độ mới dữ liệu. Tránh thay nhiều API nhỏ bằng một hợp đồng khổng lồ hoặc để một aggregator sở hữu quyết định của nhiều miền. Hãy đo call graph và chi phí thực tế, thiết kế hợp đồng theo nhu cầu consumer, kiểm thử tương thích và chuyển đổi có kiểm soát. Độ hạt phù hợp giúp giảm giao tiếp không cần thiết mà vẫn giữ các thành phần có thể thay đổi trong phạm vi trách nhiệm rõ ràng.
