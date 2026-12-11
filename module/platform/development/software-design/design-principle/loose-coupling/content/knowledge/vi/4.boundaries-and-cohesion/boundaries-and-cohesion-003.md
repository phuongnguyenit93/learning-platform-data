# Đánh giá việc giảm liên kết có làm phân tán một trách nhiệm thống nhất

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Phân biệt coupling (mức độ liên kết giữa các thành phần) với cohesion (mức độ gắn kết của trách nhiệm bên trong một thành phần).
- Nhận diện trường hợp tách phụ thuộc làm một quy tắc nghiệp vụ bị phân tán qua quá nhiều lớp hoặc module.
- Đánh giá ranh giới bằng một kịch bản thay đổi cụ thể, lần theo dữ liệu, quyết định và bất biến liên quan.
- Chọn mức tách phù hợp để giữ trách nhiệm thống nhất mà vẫn giới hạn tác động dây chuyền.

## 1. Giảm liên kết chưa đủ để tạo ra thiết kế tốt

Khi cải thiện thiết kế, ta thường muốn giảm coupling để một thành phần có thể thay đổi mà ít ảnh hưởng đến thành phần khác. Tuy nhiên, nếu chỉ tập trung làm cho các lớp ít tham chiếu trực tiếp đến nhau, ta có thể tạo ra nhiều lớp nhỏ, interface, adapter hoặc dịch vụ trung gian. Một quy tắc vốn có ý nghĩa thống nhất khi đó bị chia thành nhiều mảnh và người đọc phải lần theo nhiều nơi mới hiểu được hành vi hoàn chỉnh.

Để đánh giá một ranh giới, cần xem đồng thời hai khía cạnh:

- **Coupling (mức độ liên kết):** một thành phần phụ thuộc vào thành phần khác đến mức nào. Coupling cao thường làm thay đổi ở một nơi kéo theo thay đổi ở nơi khác.
- **Cohesion (tính gắn kết):** các dữ liệu, quyết định và hành vi bên trong một thành phần có cùng phục vụ một mục đích hay không. Cohesion cao giúp trách nhiệm của thành phần dễ giải thích và có một nơi sở hữu rõ ràng.

Mục tiêu thiết kế thường là giảm coupling không cần thiết trong khi vẫn giữ cohesion cao. Hai mục tiêu này có liên quan nhưng không tự động đạt được cùng lúc. Ta có thể giảm tham chiếu trực tiếp bằng cách tách một quy tắc thành nhiều dịch vụ, nhưng nếu các dịch vụ đó luôn phải thay đổi cùng nhau thì trách nhiệm đã bị phân tán.

Ví dụ, “tính số tiền khách hàng phải trả cho đơn hàng” là một trách nhiệm nghiệp vụ có thể bao gồm giá sản phẩm, khuyến mãi, giới hạn giảm giá, thuế và quy tắc làm tròn. Nếu mỗi quyết định được đặt ở một module không có ranh giới nghiệp vụ rõ ràng, người phát triển phải phối hợp nhiều nơi để thay một quy tắc giá duy nhất.

Ngược lại, không phải mọi bước tính toán đều phải nằm trong một lớp lớn. Thuế có thể là một chính sách riêng vì có nguồn quy tắc, chủ sở hữu và nhịp thay đổi độc lập. Điều quan trọng là hệ thống vẫn có một thành phần điều phối và chịu trách nhiệm về kết quả cuối cùng, đồng thời các hợp đồng giữa các phần thể hiện đúng bất biến nghiệp vụ.

## 2. Dấu hiệu trách nhiệm đang bị phân tán

Một trách nhiệm có thể đang bị chia nhỏ quá mức khi xuất hiện nhiều dấu hiệu cùng lúc:

1. **Không có nơi nào giải thích được kết quả cuối:** mỗi lớp chỉ biết một bước nhỏ, còn ý nghĩa của toàn bộ quy trình chỉ xuất hiện trong một chuỗi lời gọi dài.
2. **Một thay đổi nghiệp vụ cần sửa nhiều module cùng lúc:** thay giới hạn giảm giá phải cập nhật bộ kiểm tra điều kiện, bộ tính tiền, bộ xác nhận đơn và nhiều test ở các nơi khác nhau.
3. **Các thành phần luôn được thay đổi cùng nhau:** chúng được tách về mặt cấu trúc nhưng cùng có một lý do thay đổi và một nhịp phát hành.
4. **Dữ liệu trung gian bị truyền qua nhiều tầng:** các lớp tạo DTO chỉ để chuyển tiếp, đổi tên trường hoặc đóng gói lại mà không bảo vệ một quyết định nào.
5. **Bất biến bị kiểm tra ở nhiều nơi:** giới hạn giảm giá, trạng thái đơn hàng hoặc quy tắc làm tròn được lặp lại ở nhiều module, dẫn đến nguy cơ mỗi nơi hiểu một cách.
6. **Người gọi phải biết quá nhiều thứ tự:** caller phải gọi `checkEligibility()`, sau đó `calculateDiscount()`, rồi `applyCap()` và cuối cùng `roundTotal()` theo đúng thứ tự để có kết quả hợp lệ.
7. **Kiểm thử hành vi hoàn chỉnh cần dựng quá nhiều mock:** một quy tắc đơn giản đòi hỏi mock nhiều lớp nội bộ vì logic đã bị chia qua nhiều collaborator.

Không một dấu hiệu riêng lẻ nào đủ để kết luận thiết kế sai. Một quy trình nhiều bước có thể phản ánh nghiệp vụ thực sự. Cần xem các bước đó có trách nhiệm độc lập, có hợp đồng ổn định và có thể thay đổi riêng hay không.

## 3. Ví dụ: giảm coupling nhưng làm phân tán quy tắc định giá

Giả sử ứng dụng bán hàng có quy tắc: đơn hàng đủ điều kiện nhận giảm giá 10%, nhưng mức giảm không được vượt quá 500.000 đồng. Số tiền sau giảm được dùng làm cơ sở tính thuế theo chính sách hiện tại.

### 3.1. Cách triển khai ban đầu

Một lớp `OrderPricingPolicy` giữ các quyết định cùng thuộc trách nhiệm định giá:

```ts
type OrderLine = {
  unitPrice: number;
  quantity: number;
};

type PriceQuote = {
  subtotal: number;
  discount: number;
  taxableAmount: number;
  total: number;
};

class OrderPricingPolicy {
  quote(lines: OrderLine[], taxRate: number): PriceQuote {
    const subtotal = lines.reduce(
      (sum, line) => sum + line.unitPrice * line.quantity,
      0,
    );

    const eligible = subtotal >= 2_000_000;
    const discount = eligible
      ? Math.min(subtotal * 0.10, 500_000)
      : 0;

    const taxableAmount = subtotal - discount;
    const tax = Math.round(taxableAmount * taxRate);

    return {
      subtotal,
      discount,
      taxableAmount,
      total: taxableAmount + tax,
    };
  }
}
```

Ví dụ này gom các quyết định về giá vào một nơi. Trong hệ thống thật, lớp cần dùng kiểu tiền chính xác, xác định rõ đơn vị tiền tệ và quy tắc làm tròn. Mục đích ở đây là minh họa quyền sở hữu trách nhiệm: một thành phần có thể giải thích cách tạo báo giá cuối cùng.

### 3.2. Cách tách quá mức

Để giảm coupling, nhóm có thể tách từng phép tính thành một interface và một lớp riêng:

```ts
interface SubtotalCalculator {
  calculate(lines: OrderLine[]): number;
}

interface DiscountEligibilityChecker {
  isEligible(subtotal: number): boolean;
}

interface DiscountCalculator {
  calculate(subtotal: number): number;
}

interface DiscountCapApplier {
  apply(discount: number): number;
}

interface TaxableAmountCalculator {
  calculate(subtotal: number, discount: number): number;
}

interface TaxCalculator {
  calculate(amount: number, rate: number): number;
}
```

Một `CheckoutService` sau đó phải biết thứ tự phối hợp:

```ts
const subtotal = subtotalCalculator.calculate(lines);
const eligible = eligibilityChecker.isEligible(subtotal);
const rawDiscount = eligible ? discountCalculator.calculate(subtotal) : 0;
const discount = discountCapApplier.apply(rawDiscount);
const taxableAmount = taxableAmountCalculator.calculate(subtotal, discount);
const tax = taxCalculator.calculate(taxableAmount, taxRate);
const total = taxableAmount + tax;
```

Các interface làm giảm phụ thuộc trực tiếp vào lớp cụ thể, nhưng caller phải biết toàn bộ quy trình định giá và chịu trách nhiệm phối hợp các bước. Nếu một quy tắc mới yêu cầu áp dụng giới hạn giảm giá trước khi kiểm tra điều kiện, hoặc thay đổi cơ sở tính thuế, `CheckoutService` và nhiều collaborator phải được cập nhật cùng lúc.

Đây là dấu hiệu giảm coupling ở mức tham chiếu nhưng làm yếu cohesion ở mức nghiệp vụ. Những lớp nhỏ không đại diện cho các khả năng độc lập; chúng chỉ là các mảnh của một quyết định chung.

### 3.3. Một ranh giới cân bằng hơn

Ta có thể giữ một hợp đồng định giá duy nhất ở phía ứng dụng và để thành phần định giá sở hữu quy trình tổng thể:

```ts
interface OrderPricing {
  quote(request: QuoteRequest): Promise<PriceQuote>;
}

type QuoteRequest = {
  lines: OrderLine[];
  customerId: string;
  destination: string;
};

class OrderPricingService implements OrderPricing {
  constructor(
    private readonly promotions: PromotionPolicy,
    private readonly taxPolicy: TaxPolicy,
  ) {}

  async quote(request: QuoteRequest): Promise<PriceQuote> {
    const subtotal = calculateSubtotal(request.lines);
    const discount = await this.promotions.discountFor({
      customerId: request.customerId,
      subtotal,
    });
    const taxableAmount = subtotal - discount;
    const tax = this.taxPolicy.calculate(taxableAmount, request.destination);

    return buildQuote({ subtotal, discount, taxableAmount, tax });
  }
}
```

`OrderPricingService` vẫn sở hữu trách nhiệm tạo báo giá và bảo đảm các bước được phối hợp đúng. `PromotionPolicy` và `TaxPolicy` là collaborator có ý nghĩa nghiệp vụ riêng: chúng có thể được quản lý hoặc thay đổi theo chính sách khuyến mãi và quy định thuế. Caller chỉ cần gọi `quote()`.

Ranh giới tốt không nhất thiết là một lớp duy nhất. Nó là nơi tập trung một quyết định hoặc một bất biến thống nhất, trong khi các phần có lý do thay đổi độc lập được tách sau hợp đồng ổn định.

## 4. Đánh giá bằng một kịch bản thay đổi cụ thể

Không thể kết luận một thiết kế có cohesion tốt chỉ bằng cách nhìn số lượng lớp hoặc interface. Hãy chọn một thay đổi thực tế và lần theo tác động của nó.

Với ví dụ định giá, giả sử yêu cầu mới là: “Mức giảm giá 10% vẫn áp dụng, nhưng trần giảm giá thay đổi từ 500.000 lên 300.000 đồng; thuế tiếp tục tính trên số tiền sau giảm.”

Đặt cùng kịch bản này lên hai cách thiết kế:

| Câu hỏi | Tách quá mức | Ranh giới định giá thống nhất |
| --- | --- | --- |
| Tìm nơi sở hữu trần giảm giá | Có thể phải tìm `DiscountCalculator`, `DiscountCapApplier` và cấu hình của chúng. | Tìm chính sách khuyến mãi được `OrderPricingService` sử dụng. |
| Thay đổi cần thực hiện | Có thể phải sửa nhiều lớp hoặc cấu hình phân tán. | Thay chính sách hoặc giá trị cấu hình tại nơi sở hữu giới hạn. |
| Kiểm tra cơ sở tính thuế | Caller phải bảo đảm truyền đúng giá trị trung gian. | Quy trình định giá giữ thứ tự và tạo `taxableAmount`. |
| Phạm vi kiểm thử | Nhiều unit test nhỏ và một test phối hợp caller phức tạp. | Test chính sách giảm giá và test báo giá hoàn chỉnh qua hợp đồng. |
| Rủi ro | Caller có thể phối hợp sai hoặc bỏ qua một bước. | Cần kiểm soát thay đổi trong collaborator và hợp đồng của dịch vụ định giá. |

Một bài đánh giá nên ghi nhận bằng chứng, không chỉ ghi “ít coupling hơn” hoặc “nhiều lớp hơn”. Ví dụ:

1. Xác định yêu cầu mới và quy tắc nghiệp vụ bị ảnh hưởng.
2. Tìm nơi định nghĩa trần giảm giá và nơi áp dụng nó.
3. Lần theo dữ liệu từ subtotal đến discount, taxable amount và total.
4. Kiểm tra có nhiều nơi lặp lại cùng quy tắc hoặc cùng bất biến không.
5. Xác định các lớp phải sửa, lý do sửa và liệu chúng có cùng một lý do thay đổi không.
6. Chạy hoặc thiết kế kiểm thử cho báo giá hoàn chỉnh để xác nhận thứ tự và kết quả.
7. Đánh giá xem có thể thay đổi chính sách mà không bắt caller biết chi tiết bên trong không.

Nếu thay đổi một con số nghiệp vụ đòi hỏi sửa nhiều lớp chỉ để truyền giá trị qua các bước, đó là dấu hiệu trách nhiệm có thể đã bị phân tán. Nếu một chính sách thuế thay đổi độc lập và chỉ cần thay implementation của `TaxPolicy` trong khi hợp đồng báo giá giữ nguyên, việc tách đó có thể hợp lý.

## 5. Tiêu chí xác định một trách nhiệm có thống nhất không

Hãy đánh giá theo các tiêu chí sau thay vì dựa vào kích thước lớp:

### 5.1. Cùng một lý do thay đổi

Các phần thường nên ở cùng một ranh giới nếu chúng thay đổi vì cùng một quy tắc nghiệp vụ. Nếu thay trần giảm giá luôn cần xem xét điều kiện đủ điều kiện và cách áp dụng giảm giá, các quyết định này có thể thuộc cùng một chính sách khuyến mãi.

Ngược lại, nếu thay đổi thuế suất theo địa phương do bộ phận pháp chế quản lý và có lịch cập nhật độc lập, chính sách thuế có thể là collaborator riêng.

### 5.2. Cùng bảo vệ một bất biến

Bất biến là điều kiện phải luôn đúng. Ví dụ:

- Tổng giảm giá không vượt trần cho phép.
- Số tiền chịu thuế được tính từ giá trị sau khi áp dụng giảm giá theo chính sách.
- Tổng thanh toán bằng số tiền chịu thuế cộng khoản thuế được tính hợp lệ.

Nếu các bất biến này bị chia cho nhiều caller tự phối hợp, rất dễ xuất hiện đường gọi bỏ sót bước hoặc áp dụng sai thứ tự. Nên đặt quyền bảo vệ bất biến ở một thành phần có đủ thông tin để thực thi nó.

### 5.3. Cùng sở hữu dữ liệu và vòng đời

Các dữ liệu luôn được đọc, cập nhật và xác nhận cùng nhau có thể thuộc một ranh giới. Nếu một quy tắc chỉ có ý nghĩa khi đi cùng một nhóm dữ liệu, tách nó ra xa có thể khiến caller phải truyền nhiều tham số hoặc trạng thái trung gian.

Tuy nhiên, dùng chung dữ liệu không tự động có nghĩa phải ở cùng một lớp. Một đối tượng có thể được truyền qua hợp đồng rõ ràng giữa hai thành phần độc lập nếu mỗi bên có trách nhiệm riêng.

### 5.4. Có thể giải thích trách nhiệm bằng một câu

Một thành phần tốt thường có thể được mô tả bằng một câu cụ thể, chẳng hạn: “OrderPricingService tạo báo giá cuối cùng theo chính sách khuyến mãi và thuế.” Nếu mô tả thành phần là “nhận dữ liệu rồi gọi năm dịch vụ nhỏ theo đúng thứ tự”, có thể nó chỉ đang chuyển tiếp và chưa sở hữu một trách nhiệm rõ.

### 5.5. Caller có phải biết quy trình nội bộ không?

Caller nên biết khả năng mà thành phần cung cấp và dữ liệu cần truyền. Caller không nên phải biết chi tiết các bước nội bộ, thứ tự phối hợp hoặc cách bảo vệ bất biến của thành phần kia. Nếu caller phải hiểu các chi tiết đó, abstraction có thể chưa đủ hoàn chỉnh.

## 6. Khi nào nên tách một phần trách nhiệm?

Tách là hợp lý khi phần được tách có một hoặc nhiều đặc điểm sau:

- Có lý do thay đổi độc lập và tương đối ổn định.
- Có chính sách hoặc thuật toán riêng, có thể mô tả bằng hợp đồng có ý nghĩa.
- Có chủ sở hữu nghiệp vụ hoặc nhóm vận hành riêng.
- Có thể kiểm thử độc lập mà không cần tái tạo toàn bộ quy trình của thành phần gọi.
- Có thể thay implementation mà không buộc caller thay đổi cách phối hợp.
- Có yêu cầu bảo mật, hiệu năng, khả năng mở rộng hoặc triển khai khác biệt đủ lớn để cần ranh giới riêng.

Ví dụ, bộ quy tắc thuế theo quốc gia có thể được tách thành `TaxPolicy` nếu nó có nguồn dữ liệu và nhịp thay đổi riêng. Bộ tính tổng tiền vẫn chịu trách nhiệm bảo đảm kết quả cuối cùng tuân thủ quy trình định giá. Ranh giới này giảm coupling giữa logic định giá và chi tiết chính sách thuế mà không bắt mọi caller tự tính thuế.

Một số trường hợp thường chưa cần tách:

- Một hàm chỉ chuyển tiếp một tham số và không tạo ra quyết định hay bảo vệ bất biến nào.
- Một interface chỉ có một implementation, không có nhu cầu thay thế hoặc ranh giới kiểm thử rõ ràng.
- Một lớp chỉ được tạo để chứa một dòng logic nhưng khiến người đọc phải nhảy qua nhiều tệp.
- Các phần luôn được sửa, phát hành và kiểm thử cùng nhau, không có lý do sở hữu độc lập.

Đây là tín hiệu để xem xét lại thiết kế, không phải quy tắc cấm tách. Một lớp nhỏ vẫn có thể hữu ích nếu nó đặt tên cho khái niệm nghiệp vụ hoặc bảo vệ một quy tắc quan trọng.

## 7. Phân biệt phân tách trách nhiệm với phân tán triển khai

Tách một lớp trong cùng tiến trình khác với đưa một phần nghiệp vụ thành dịch vụ độc lập qua mạng. Khi tách thành service hoặc microservice, ngoài coupling ở mã nguồn, ta còn có coupling qua giao tiếp và vận hành:

- **Độ trễ và lỗi mạng:** một quy trình trước đây là lời gọi hàm có thể trở thành nhiều request từ xa.
- **Tính nhất quán dữ liệu:** một quy tắc cần cập nhật nhiều dữ liệu có thể không còn nằm trong cùng transaction.
- **Phiên bản hợp đồng:** các dịch vụ có thể triển khai ở thời điểm khác nhau, nên cần tương thích ngược và giai đoạn chuyển tiếp.
- **Quan sát và xử lý lỗi:** cần correlation ID, tracing, timeout, retry và cơ chế xử lý thao tác dở dang.
- **Quyền sở hữu:** nhóm cần xác định rõ dịch vụ nào chịu trách nhiệm cho quyết định nghiệp vụ và dữ liệu nào là nguồn sự thật.

Không nên chuyển một trách nhiệm thống nhất qua nhiều dịch vụ chỉ để làm sơ đồ kiến trúc có vẻ ít phụ thuộc. Nếu quy trình cần nhiều bước đồng bộ và cùng bảo vệ một bất biến, việc phân tán có thể làm tăng chi phí phối hợp và giảm độ tin cậy.

Ngược lại, một ranh giới triển khai riêng có thể hợp lý khi năng lực đó có vòng đời, tải, bảo mật, quyền sở hữu hoặc nhu cầu phát hành độc lập. Khi đó, cần thiết kế hợp đồng và quy trình nhất quán phù hợp, ví dụ orchestration rõ ràng, sự kiện nghiệp vụ và xử lý bù trừ khi không thể dùng một transaction chung.

## 8. Cách thiết kế lại khi trách nhiệm bị phân tán

Khi nhận thấy một quy tắc đang bị rải qua nhiều module, có thể cải thiện theo các bước:

1. **Đặt tên trách nhiệm:** mô tả bằng một câu gồm hành động và đối tượng, ví dụ “tạo báo giá đơn hàng”.
2. **Tìm bất biến chung:** liệt kê điều kiện phải luôn đúng và dữ liệu cần để bảo vệ chúng.
3. **Lần theo kịch bản thay đổi:** xác định các nơi phải sửa khi một quy tắc thay đổi và phân biệt phần thay đổi vì cùng lý do với phần chỉ bị ảnh hưởng do phụ thuộc kỹ thuật.
4. **Chọn nơi sở hữu quyết định:** gom quy trình và bất biến vào một thành phần có tên, hợp đồng và trách nhiệm rõ.
5. **Tách collaborator có lý do độc lập:** giữ chúng sau interface nhỏ, ổn định; tránh tạo lớp chỉ để chuyển tiếp.
6. **Giảm hiểu biết của caller:** cung cấp một thao tác ở mức nghiệp vụ để caller không phải phối hợp từng bước nội bộ.
7. **Kiểm thử hành vi hoàn chỉnh:** xác nhận kết quả, thứ tự áp dụng quy tắc và các trường hợp biên qua hợp đồng công khai.
8. **Đánh giá lại chi phí:** kiểm tra số điểm phải sửa, độ phức tạp phối hợp, khả năng thay thế và độ rõ của quyền sở hữu.

Trong ví dụ định giá, `CheckoutService` có thể gọi `OrderPricing.quote()` một lần. Bên trong, dịch vụ định giá phối hợp `PromotionPolicy` và `TaxPolicy`. Caller không phải biết cách tính giảm giá, trần giảm giá hoặc cơ sở tính thuế. Nếu chính sách khuyến mãi thay đổi, nhóm sửa nơi sở hữu chính sách đó và kiểm tra lại hợp đồng báo giá.

## 9. Một mẫu đánh giá ngắn cho thay đổi thực tế

Khi review một đề xuất tách lớp hoặc module, hãy ghi lại các câu trả lời sau:

| Câu hỏi | Bằng chứng cần tìm |
| --- | --- |
| Trách nhiệm nào đang được tách? | Mô tả nghiệp vụ trước và sau khi tách. |
| Phần được tách có lý do thay đổi riêng không? | Kịch bản thay đổi và chủ sở hữu quy tắc. |
| Bất biến nào phải được giữ? | Điều kiện, dữ liệu và thứ tự thao tác. |
| Caller có phải phối hợp nhiều bước không? | Chuỗi lời gọi và dữ liệu trung gian. |
| Có giảm số nơi cần sửa khi thay đổi không? | Danh sách tệp/module phải cập nhật trong kịch bản cụ thể. |
| Có phát sinh coupling mới không? | Hợp đồng, mạng, transaction, cấu hình hoặc phiên bản. |
| Kiểm thử nào chứng minh ranh giới hoạt động? | Unit test, contract test, integration test hoặc test quy trình. |

Một thay đổi có thể tăng số lượng lớp nhưng vẫn cải thiện thiết kế nếu nó gom đúng quyết định vào một nơi và tách phần có nhịp thay đổi riêng. Ngược lại, một thay đổi có thể giảm số import trực tiếp nhưng làm caller phải điều phối nhiều thành phần hơn; khi đó lợi ích giảm coupling chưa chắc bù được chi phí mất cohesion.

## 10. Checklist cân bằng coupling và cohesion

- Mỗi thành phần có trách nhiệm có thể giải thích bằng một câu rõ ràng không?
- Những dữ liệu và quyết định bên trong có cùng phục vụ một mục đích không?
- Các phần được tách có lý do thay đổi hoặc quyền sở hữu thực sự độc lập không?
- Một kịch bản thay đổi cụ thể cần sửa bao nhiêu nơi và vì sao?
- Có bất biến nào đang bị kiểm tra hoặc triển khai lặp lại ở nhiều module không?
- Caller có phải biết thứ tự các bước nội bộ để tạo ra kết quả hợp lệ không?
- Interface có biểu đạt khả năng nghiệp vụ hay chỉ phản chiếu tên phương thức của lớp cụ thể?
- Việc tách có tạo thêm lỗi mạng, transaction phân tán, phiên bản hợp đồng hoặc chi phí vận hành không?
- Có kiểm thử hành vi hoàn chỉnh tại ranh giới để chứng minh trách nhiệm vẫn thống nhất không?

Giảm liên kết có giá trị khi nó giúp các thành phần thay đổi độc lập mà vẫn giữ trách nhiệm và bất biến ở nơi dễ hiểu. Hãy dùng kịch bản thay đổi để kiểm chứng ranh giới: nếu một quy tắc thống nhất bị chia qua nhiều nơi và caller phải tự phối hợp chúng, cần xem xét gom lại quyền sở hữu. Nếu phần được tách có lý do thay đổi độc lập và hợp đồng rõ ràng, nó có thể làm coupling thấp hơn mà vẫn giữ cohesion tốt.
