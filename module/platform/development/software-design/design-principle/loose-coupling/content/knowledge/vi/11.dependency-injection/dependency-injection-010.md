# Tiêm hàm, chiến lược hoặc nguồn dữ liệu cho điểm biến đổi nhỏ

Không phải mọi điểm biến đổi trong phần mềm đều cần một interface lớn hoặc một hệ thống plugin. Đôi khi một thành phần chỉ cần thay cách tính phí, chọn cách sắp xếp, đọc một bộ quy tắc hoặc lấy dữ liệu cấu hình. Nếu viết cứng lựa chọn đó bên trong lớp, mỗi lần thay đổi có thể buộc phải sửa và kiểm thử lại logic chính. Nếu tạo quá nhiều lớp và abstraction, việc đọc mã cũng trở nên khó khăn.

Một cách cân bằng là **tiêm phụ thuộc đúng tại điểm biến đổi**. Với một hành vi nhỏ, có thể tiêm một hàm. Với một nhóm hành vi hoặc thuật toán có cấu trúc, có thể tiêm một đối tượng chiến lược. Khi điều thay đổi là dữ liệu hoặc nguồn cung cấp dữ liệu, có thể tiêm một nguồn dữ liệu qua hợp đồng phù hợp.

Cả ba cách đều áp dụng Dependency Injection: thành phần sử dụng khai báo thứ nó cần, còn bên ngoài cung cấp lựa chọn cụ thể. Khác biệt nằm ở bản chất của điểm biến đổi. Chọn đúng hình thức giúp giữ hợp đồng nhỏ, giới hạn coupling và tránh xây dựng abstraction lớn hơn nhu cầu.

## 1. Xác định điểm biến đổi trước khi chọn cách tiêm

**Điểm biến đổi (variation point)** là vị trí mà hành vi, thuật toán, chính sách hoặc dữ liệu có thể thay đổi giữa môi trường, khách hàng, yêu cầu hoặc thời điểm khác nhau.

Ví dụ trong một ứng dụng bán hàng:

- Phí giao hàng được tính theo khoảng cách hoặc theo vùng.
- Mức chiết khấu phụ thuộc vào hạng thành viên.
- Danh sách sản phẩm nổi bật được lấy từ cấu hình hoặc dịch vụ quản trị.
- Cách sắp xếp kết quả tìm kiếm thay đổi theo màn hình.
- Đồng hồ hệ thống được thay bằng đồng hồ giả trong kiểm thử.

Trước khi tiêm phụ thuộc, hãy hỏi:

1. Điều gì có thể thay đổi?
2. Ai sở hữu quy tắc hoặc dữ liệu đó?
3. Thành phần sử dụng cần một hành động, một nhóm hành vi hay chỉ cần đọc dữ liệu?
4. Việc thay đổi xảy ra khi khởi động ứng dụng, theo request hay trong lúc chạy?
5. Consumer cần biết những cam kết nào để sử dụng phụ thuộc đúng?

Câu trả lời quyết định hình dạng hợp đồng. Nếu chỉ cần một phép tính, một hàm thường đủ. Nếu cần một thuật toán có nhiều bước và trạng thái riêng, một chiến lược có thể phù hợp. Nếu cần đọc dữ liệu từ một nguồn có thể thay thế, một data source hoặc repository có thể phù hợp hơn.

Không nên bắt đầu bằng câu hỏi “có nên tạo interface không?”. Hãy bắt đầu bằng nhu cầu của consumer và ranh giới của điều có thể thay đổi.

## 2. Tiêm hàm cho một hành vi nhỏ

Khi điểm biến đổi chỉ là một phép tính hoặc một quyết định đơn giản, có thể truyền trực tiếp một hàm. Hàm được dùng như một dependency: consumer gọi nó nhưng không cần biết cách hàm được tạo hoặc cài đặt.

Ví dụ, dịch vụ lập hóa đơn cần tính phí giao hàng:

~~~ts
type DeliveryInput = {
  distanceKm: number;
  orderTotalMinor: number;
};

type DeliveryFeeCalculator = (
  input: DeliveryInput
) => number;

class CheckoutService {
  constructor(
    private readonly calculateDeliveryFee: DeliveryFeeCalculator
  ) {}

  calculateTotal(
    itemsTotalMinor: number,
    delivery: DeliveryInput
  ): number {
    return itemsTotalMinor + this.calculateDeliveryFee(delivery);
  }
}
~~~

Có thể cung cấp một chính sách tính phí mặc định:

~~~ts
const standardDeliveryFee: DeliveryFeeCalculator = input => {
  if (input.orderTotalMinor >= 500_000) {
    return 0;
  }

  if (input.distanceKm <= 5) {
    return 20_000;
  }

  return 20_000 + Math.ceil(input.distanceKm - 5) * 3_000;
};

const checkout = new CheckoutService(standardDeliveryFee);
~~~

Khi có chương trình miễn phí giao hàng theo khu vực, có thể cung cấp một hàm khác:

~~~ts
const campaignDeliveryFee: DeliveryFeeCalculator = input => {
  if (input.distanceKm <= 10) {
    return 0;
  }

  return Math.ceil(input.distanceKm - 10) * 4_000;
};

const campaignCheckout = new CheckoutService(campaignDeliveryFee);
~~~

CheckoutService không phải thay đổi. Nó chỉ gọi hàm đã được cung cấp. Điểm biến đổi được giới hạn trong dependency tính phí.

### Khi nào tiêm hàm phù hợp?

Tiêm hàm thường phù hợp khi:

- Chỉ có một hành động hoặc phép tính cần thay thế.
- Hành vi không cần giữ trạng thái riêng giữa các lần gọi.
- Đầu vào và kết quả có thể mô tả bằng kiểu đơn giản.
- Consumer không cần gọi nhiều thao tác liên quan trên cùng dependency.
- Một hàm thuần hoặc callback là đủ để biểu đạt cam kết.

Ví dụ khác gồm bộ so sánh dùng khi sắp xếp, bộ chuyển đổi một giá trị, quy tắc xác định thời điểm hết hạn hoặc hàm tạo mã định danh.

Một hàm nhỏ có thể dễ đọc hơn interface chỉ có một phương thức. Tuy nhiên, nếu hàm cần nhiều cấu hình, vòng đời hoặc nhiều thao tác cộng tác, một function type đơn lẻ có thể không còn diễn đạt đủ hợp đồng.

## 3. Tiêm chiến lược cho một nhóm hành vi có liên quan

Khi điểm biến đổi bao gồm nhiều thao tác hoặc một thuật toán có cấu trúc, có thể dùng **Strategy pattern**. Consumer phụ thuộc vào một hợp đồng chiến lược; mỗi implementation cung cấp một cách thực hiện có thể thay thế.

Ví dụ, hệ thống tính phí vận chuyển có nhiều cách tính:

~~~ts
type Shipment = {
  weightKg: number;
  distanceKm: number;
  destinationZone: string;
};

type ShippingQuote = {
  feeMinor: number;
  estimatedDays: number;
};

interface ShippingStrategy {
  quote(shipment: Shipment): ShippingQuote;
}
~~~

Một chiến lược tính phí tiêu chuẩn:

~~~ts
class StandardShippingStrategy implements ShippingStrategy {
  quote(shipment: Shipment): ShippingQuote {
    const zoneSurcharge =
      shipment.destinationZone === "remote" ? 30_000 : 0;

    return {
      feeMinor:
        25_000 +
        Math.ceil(shipment.weightKg) * 5_000 +
        Math.ceil(shipment.distanceKm / 10) * 2_000 +
        zoneSurcharge,
      estimatedDays: 3
    };
  }
}
~~~

Một chiến lược giao nhanh:

~~~ts
class ExpressShippingStrategy implements ShippingStrategy {
  quote(shipment: Shipment): ShippingQuote {
    return {
      feeMinor:
        60_000 +
        Math.ceil(shipment.weightKg) * 8_000,
      estimatedDays: 1
    };
  }
}
~~~

Dịch vụ sử dụng chiến lược:

~~~ts
class ShippingService {
  constructor(
    private readonly strategy: ShippingStrategy
  ) {}

  quote(shipment: Shipment): ShippingQuote {
    return this.strategy.quote(shipment);
  }
}
~~~

Điểm lắp ráp chọn chiến lược phù hợp:

~~~ts
const shipping = new ShippingService(
  new ExpressShippingStrategy()
);
~~~

ShippingService không phải biết công thức của từng chiến lược. Nếu cần thay đổi thuật toán, có thể cung cấp một implementation khác miễn là nó giữ đúng hợp đồng ShippingStrategy.

### Khi nào chiến lược phù hợp hơn hàm?

Một chiến lược hữu ích khi:

- Có nhiều implementation với cùng mục tiêu nhưng cách thực hiện khác nhau.
- Hành vi có nhiều bước hoặc cần phối hợp các quy tắc liên quan.
- Cần cấu hình riêng hoặc dependency riêng cho từng thuật toán.
- Muốn kiểm thử mỗi thuật toán độc lập.
- Cần mở rộng nhiều lựa chọn mà không thêm nhiều nhánh điều kiện vào consumer.

Nếu chỉ có một phép tính nhỏ, tạo nhiều class chiến lược có thể làm tăng số khái niệm không cần thiết. Có thể dùng function injection trước, rồi chuyển sang Strategy khi hành vi phát triển thành một đơn vị có cấu trúc.

## 4. Tiêm nguồn dữ liệu khi điều thay đổi là dữ liệu

Không phải điểm biến đổi nào cũng là thuật toán. Đôi khi logic của consumer ổn định, nhưng dữ liệu nó sử dụng thay đổi theo môi trường, khách hàng hoặc thời điểm.

Ví dụ, dịch vụ hiển thị sản phẩm nổi bật cần lấy danh sách mã sản phẩm. Danh sách này có thể đến từ file cấu hình, database, remote configuration hoặc một API quản trị.

Có thể định nghĩa một hợp đồng chỉ đọc:

~~~ts
type FeaturedProducts = Readonly<{
  productIds: readonly string[];
  validUntil: string;
}>;

interface FeaturedProductSource {
  getCurrent(): Promise<FeaturedProducts>;
}

class FeaturedProductService {
  constructor(
    private readonly source: FeaturedProductSource
  ) {}

  async getFeaturedProductIds(): Promise<readonly string[]> {
    const data = await this.source.getCurrent();
    return data.productIds;
  }
}
~~~

Một implementation đọc dữ liệu từ cấu hình tĩnh:

~~~ts
class StaticFeaturedProductSource implements FeaturedProductSource {
  async getCurrent(): Promise<FeaturedProducts> {
    return {
      productIds: ["P-100", "P-205"],
      validUntil: "2026-12-31T23:59:59Z"
    };
  }
}
~~~

Một implementation khác có thể đọc từ API:

~~~ts
class ApiFeaturedProductSource implements FeaturedProductSource {
  constructor(private readonly client: FeaturedConfigClient) {}

  async getCurrent(): Promise<FeaturedProducts> {
    const response = await this.client.fetchFeaturedProducts();

    return {
      productIds: response.items.map(item => item.productId),
      validUntil: response.expiresAt
    };
  }
}
~~~

FeaturedProductService không cần biết dữ liệu đến từ file hay API. Nó chỉ dựa vào hợp đồng cung cấp danh sách sản phẩm và thời hạn áp dụng.

### Điều cần quy định trong hợp đồng nguồn dữ liệu

Một data source không chỉ cần có phương thức get. Hãy xác định những cam kết consumer cần biết:

- Dữ liệu có thể không tồn tại hay luôn có giá trị mặc định?
- Kết quả là snapshot tại thời điểm gọi hay có thể thay đổi sau khi trả về?
- Dữ liệu có thời hạn hoặc phiên bản không?
- Nguồn có thể trả dữ liệu cũ khi hệ thống bên ngoài không sẵn sàng không?
- Lỗi đọc được biểu diễn thế nào và có thể thử lại không?
- Dữ liệu có được xác thực trước khi trả cho consumer không?
- Ai chịu trách nhiệm cache, làm mới và vô hiệu hóa cache?

Nếu consumer cần quyết định dựa trên cấu hình mới nhất, việc dùng cache có thể làm thay đổi ngữ nghĩa. Nếu chỉ cần snapshot ổn định trong một request, cache hoặc dữ liệu đã nạp khi khởi động có thể phù hợp. Những khác biệt đó cần được phản ánh trong hợp đồng.

## 5. So sánh ba hình thức tiêm

| Hình thức | Consumer cần gì? | Hợp đồng thường dùng | Ví dụ |
|---|---|---|---|
| Hàm | Một hành động hoặc phép tính nhỏ | Function type | Tính phí, so sánh, kiểm tra điều kiện |
| Chiến lược | Một cách thực hiện có cấu trúc hoặc nhiều bước | Interface hoặc protocol | Tính giá theo chính sách, vận chuyển, phân loại |
| Nguồn dữ liệu | Một tập dữ liệu hoặc snapshot có ý nghĩa | Query interface, repository hoặc data source | Cấu hình, danh sách nổi bật, tỷ giá, danh mục |

Có thể dùng một câu hỏi nhanh:

- Nếu dependency có thể được diễn đạt tự nhiên bằng “hãy thực hiện phép tính này”, hãy cân nhắc tiêm hàm.
- Nếu dependency có thể được diễn đạt bằng “hãy áp dụng một cách xử lý trong số các chiến lược”, hãy cân nhắc Strategy.
- Nếu dependency có thể được diễn đạt bằng “hãy cung cấp dữ liệu theo hợp đồng này”, hãy cân nhắc nguồn dữ liệu.

Đây là hướng dẫn lựa chọn, không phải quy tắc cứng. Một data source có thể được biểu diễn bằng hàm nếu chỉ cần một truy vấn đơn giản. Một chiến lược có thể được biểu diễn bằng object literal thay vì class. Hình thức nên theo độ phức tạp thực tế và cách consumer sử dụng.

## 6. Chọn mức abstraction nhỏ nhất đáp ứng nhu cầu

Một điểm biến đổi nhỏ không cần một interface tổng quát chỉ để tuân thủ hình thức. Ví dụ, nếu dịch vụ chỉ cần biết một hàm xác định ngày làm việc tiếp theo, function injection có thể đủ:

~~~ts
type NextBusinessDay = (date: Date) => Date;

class ReminderService {
  constructor(
    private readonly nextBusinessDay: NextBusinessDay
  ) {}

  scheduleFrom(date: Date): Date {
    return this.nextBusinessDay(date);
  }
}
~~~

Nếu quy tắc ngày làm việc cần lịch nghỉ lễ, múi giờ, quốc gia và nhiều thao tác kiểm tra, một abstraction có cấu hình có thể phù hợp hơn:

~~~ts
interface BusinessCalendar {
  isBusinessDay(date: Date): boolean;
  nextBusinessDay(date: Date): Date;
}
~~~

Không nên chọn abstraction chỉ dựa trên số dòng mã. Hãy xét số khái niệm mà consumer cần hiểu, số cam kết phải duy trì và khả năng thay đổi trong tương lai.

Một abstraction tốt có thể nhỏ nhưng vẫn rõ. Một abstraction quá tổng quát có thể tạo ra API khó dùng, nhiều tham số tùy chọn hoặc các phương thức không liên quan. Hãy ưu tiên hợp đồng tập trung vào một nhu cầu cụ thể.

## 7. Kết hợp hàm, chiến lược và nguồn dữ liệu

Một use case có thể có nhiều điểm biến đổi khác nhau. Không cần ép tất cả vào một loại dependency.

Ví dụ, dịch vụ báo giá đơn hàng cần:
- Một chiến lược tính chiết khấu.
- Một hàm làm tròn tiền.
- Một nguồn dữ liệu tỷ giá.

~~~ts
type DiscountPolicy = {
  calculateDiscount(itemsTotalMinor: number): number;
};

type MoneyRounder = (amount: number) => number;

type ExchangeRates = Readonly<{
  baseCurrency: string;
  rates: Readonly<Record<string, number>>;
  observedAt: string;
}>;

interface ExchangeRateSource {
  getLatest(): Promise<ExchangeRates>;
}

class QuoteService {
  constructor(
    private readonly discount: DiscountPolicy,
    private readonly roundMoney: MoneyRounder,
    private readonly exchangeRates: ExchangeRateSource
  ) {}

  async quote(itemsTotalMinor: number, targetCurrency: string) {
    const discountMinor =
      this.discount.calculateDiscount(itemsTotalMinor);

    const discounted = itemsTotalMinor - discountMinor;
    const rates = await this.exchangeRates.getLatest();

    const rate = rates.rates[targetCurrency];
    if (rate === undefined) {
      throw new Error("Unsupported currency");
    }

    return this.roundMoney(discounted * rate);
  }
}
~~~

Mỗi dependency thể hiện một điểm biến đổi riêng. QuoteService điều phối việc sử dụng chúng; nó không tự quyết định chính sách giảm giá, cách làm tròn hoặc cách tải tỷ giá.

Trong một hệ thống thật, cần làm rõ đơn vị của itemsTotalMinor, tỷ giá được áp dụng tại thời điểm nào, cách quy đổi giữa đơn vị tiền nhỏ nhất và cách xử lý dữ liệu tỷ giá quá hạn. Ví dụ minh họa ranh giới phụ thuộc; các quy tắc tài chính phải được định nghĩa và kiểm thử theo yêu cầu nghiệp vụ cụ thể.

## 8. Tiêm phụ thuộc theo cấu hình hay theo request?

Một dependency có thể được chọn tại thời điểm khởi động hoặc theo từng request. Hai trường hợp có cách lắp ráp khác nhau.

### Chọn tại thời điểm khởi động

Phù hợp khi implementation phụ thuộc môi trường hoặc cấu hình triển khai:

~~~ts
const feeCalculator =
  config.deliveryMode === "campaign"
    ? campaignDeliveryFee
    : standardDeliveryFee;

const checkout = new CheckoutService(feeCalculator);
~~~

Ứng dụng chọn một chính sách khi khởi động. Mọi request dùng cùng implementation cho đến khi ứng dụng được cấu hình hoặc triển khai lại.

### Chọn theo request

Phù hợp khi người dùng hoặc ngữ cảnh nghiệp vụ được phép chọn một phương thức hợp lệ:

~~~ts
class ShippingStrategyRegistry {
  constructor(
    private readonly strategies: Readonly<
      Record<string, ShippingStrategy>
    >
  ) {}

  get(method: string): ShippingStrategy {
    const strategy = this.strategies[method];

    if (!strategy) {
      throw new Error("Unsupported shipping method");
    }

    return strategy;
  }
}
~~~

Application layer xác thực phương thức được yêu cầu, sau đó chọn chiến lược từ registry. Không nên để dữ liệu đầu vào tùy ý quyết định việc khởi tạo một lớp hoặc module bất kỳ. Danh sách implementation được phép cần được đăng ký và kiểm soát tại điểm lắp ráp.

Khi lựa chọn theo request, cần xem xét quyền truy cập, tenant, giới hạn sử dụng và việc implementation có giữ trạng thái giữa các request hay không. Một chiến lược mutable dùng chung không an toàn có thể làm dữ liệu của request này ảnh hưởng request khác.

## 9. Giá trị mặc định và cách xử lý khi không có dependency

Một số điểm biến đổi có lựa chọn mặc định. Có thể cấu hình mặc định tại composition root:

~~~ts
const calculator =
  config.deliveryMode === "campaign"
    ? campaignDeliveryFee
    : standardDeliveryFee;

const checkout = new CheckoutService(calculator);
~~~

Nếu consumer được phép hoạt động với một mặc định rõ ràng, có thể đặt mặc định trong factory hoặc điểm lắp ráp. Điều này giúp chính sách mặc định được quản lý ở một nơi.

Cần phân biệt:
- **Không có cấu hình:** ứng dụng nên dùng mặc định, từ chối khởi động hay báo lỗi?
- **Nguồn dữ liệu tạm thời không sẵn sàng:** có thể dùng snapshot gần nhất hay phải dừng thao tác?
- **Không có chiến lược phù hợp:** có thể dùng phương án mặc định hay đây là lỗi đầu vào?
- **Hàm không được cung cấp:** dependency là tùy chọn hay bắt buộc?

Không nên âm thầm dùng một hành vi mặc định khi nó có thể thay đổi kết quả nghiệp vụ hoặc gây rủi ro. Nếu dependency bắt buộc, constructor hoặc factory nên bảo đảm nó luôn được cung cấp hợp lệ.

## 10. Kiểm thử từng loại dependency

Một lợi ích của việc tiêm đúng điểm biến đổi là có thể kiểm thử consumer mà không cần khởi tạo mọi implementation thật.

### Kiểm thử hàm

Có thể truyền một hàm xác định để kiểm tra cách consumer sử dụng kết quả:

~~~ts
it("uses the injected delivery fee", () => {
  const fixedFee: DeliveryFeeCalculator = () => 15_000;
  const checkout = new CheckoutService(fixedFee);

  const total = checkout.calculateTotal(100_000, {
    distanceKm: 20,
    orderTotalMinor: 100_000
  });

  expect(total).toBe(115_000);
});
~~~

Kiểm thử này tập trung vào cách CheckoutService kết hợp kết quả tính phí với tổng tiền. Công thức của từng chính sách cần có kiểm thử riêng.

### Kiểm thử chiến lược

Có thể kiểm thử mỗi chiến lược độc lập với các đầu vào đại diện và trường hợp biên. Sau đó kiểm tra consumer sử dụng hợp đồng đúng:

~~~ts
const fixedStrategy: ShippingStrategy = {
  quote: () => ({
    feeMinor: 12_000,
    estimatedDays: 2
  })
};

const shipping = new ShippingService(fixedStrategy);
~~~

Kiểm thử consumer không cần biết thuật toán bên trong. Kiểm thử riêng StandardShippingStrategy và ExpressShippingStrategy xác nhận mỗi implementation tuân thủ các quy tắc đã công bố.

### Kiểm thử nguồn dữ liệu

Có thể cung cấp nguồn dữ liệu giả để kiểm tra consumer với dữ liệu ổn định:

~~~ts
const fakeSource: FeaturedProductSource = {
  async getCurrent() {
    return {
      productIds: ["P-1", "P-2"],
      validUntil: "2026-12-31T23:59:59Z"
    };
  }
};
~~~

Ngoài kiểm thử consumer, cần kiểm thử implementation nguồn dữ liệu thật về schema, lỗi mạng, timeout, cache và dữ liệu hết hạn. Fake source không chứng minh API bên ngoài trả dữ liệu đúng.

## 11. Quản lý lỗi, trạng thái và tính xác định

Hàm, chiến lược và nguồn dữ liệu có thể có các đặc tính khác nhau:

- Hàm thuần thường dễ dự đoán; hàm truy cập thời gian, ngẫu nhiên hoặc trạng thái ngoài có thể không thuần.
- Strategy có thể giữ cấu hình hoặc trạng thái; cần xác định instance có được chia sẻ giữa các request không.
- Data source thường có I/O, độ trễ và lỗi; cần xác định timeout, retry, cache và tính nhất quán.

Consumer cần biết những gì thuộc hợp đồng. Ví dụ, nếu một hàm có thể ném lỗi, kiểu hàm trong TypeScript không tự mô tả danh sách lỗi. Nếu nguồn dữ liệu có thể trả snapshot cũ, hợp đồng nên có timestamp hoặc version. Nếu chiến lược cần cấu hình, cấu hình nên bất biến trong phạm vi sử dụng hoặc có quy tắc cập nhật an toàn.

Đối với thao tác có tác dụng phụ, cần tránh retry tùy tiện. Một hàm gửi email hoặc thu tiền không giống hàm tính tổng. Nếu lời gọi có thể được thực hiện nhiều lần, hãy xác định tính idempotent, mã yêu cầu hoặc cơ chế chống lặp phù hợp.

## 12. Tránh overengineering tại điểm biến đổi nhỏ

Tiêm phụ thuộc có thể bị lạm dụng nếu mọi phép tính đều được bọc trong interface, factory và container. Hãy nhận diện chi phí mà abstraction mới tạo ra.

Một abstraction có thể không cần thiết nếu:
- Chỉ có một hành vi đơn giản, ổn định và không có nhu cầu thay thế.
- Hàm thuần có thể biểu diễn đầy đủ nhu cầu.
- Không có ranh giới cần bảo vệ hoặc dependency không tạo tác dụng phụ.
- Việc thêm lớp mới làm người đọc phải điều hướng qua nhiều file chỉ để hiểu một phép tính.

Ngược lại, abstraction có giá trị khi:
- Hành vi thay đổi theo chính sách hoặc môi trường.
- Nguồn dữ liệu có thể thay thế hoặc cần fake trong kiểm thử.
- Cần tách I/O khỏi logic nghiệp vụ.
- Có nhiều implementation cần cùng tuân thủ một hợp đồng.
- Cần kiểm soát vòng đời, trạng thái hoặc quyền truy cập.

Có thể bắt đầu bằng một hàm hoặc object literal nhỏ. Khi nhu cầu tăng lên, chuyển sang Strategy hoặc data source interface mà không phải thay đổi trách nhiệm của consumer nếu hợp đồng ban đầu đã diễn đạt đúng nhu cầu.

## 13. Quy trình lựa chọn và tiêm tại điểm biến đổi

Khi một thành phần có một hành vi hoặc nguồn dữ liệu có khả năng thay đổi, hãy thực hiện theo trình tự:

1. **Xác định điểm biến đổi:** mô tả phần có thể thay đổi và lý do thay đổi.
2. **Tìm consumer:** xác định thành phần nào cần hành vi hoặc dữ liệu đó.
3. **Chọn hình thức nhỏ nhất:** hàm cho một hành động nhỏ, Strategy cho nhóm hành vi, data source cho dữ liệu.
4. **Thiết kế hợp đồng theo nhu cầu:** đặt tên và kiểu dữ liệu theo ngôn ngữ của consumer; mô tả kết quả và lỗi.
5. **Xác định thời điểm lựa chọn:** chọn tại startup, theo request hoặc theo một ngữ cảnh nghiệp vụ có kiểm soát.
6. **Lắp ráp bên ngoài:** tạo implementation và truyền vào qua constructor, tham số hoặc factory.
7. **Quy định vòng đời và trạng thái:** xác định có thể chia sẻ instance hay cần instance riêng; xác định ai làm mới hoặc giải phóng tài nguyên.
8. **Kiểm thử consumer và provider:** dùng fake để kiểm tra consumer, kiểm thử riêng implementation và hợp đồng.
9. **Theo dõi độ phức tạp:** nếu abstraction không còn phản ánh nhu cầu hoặc tạo nhiều tầng không cần thiết, đơn giản hóa.

## 14. Checklist review

- [ ] Điểm biến đổi và lý do thay đổi đã được xác định rõ chưa?
- [ ] Consumer thực sự cần một hàm, một nhóm hành vi hay dữ liệu?
- [ ] Hợp đồng có nhỏ và diễn đạt đúng nhu cầu không?
- [ ] Có làm rò rỉ kiểu dữ liệu hoặc chi tiết của implementation không?
- [ ] Implementation được chọn tại điểm lắp ráp phù hợp chưa?
- [ ] Lựa chọn diễn ra theo cấu hình hay theo request, và có được kiểm soát không?
- [ ] Mặc định, lỗi, timeout và dữ liệu hết hạn có ngữ nghĩa rõ chưa?
- [ ] Dependency có giữ trạng thái và có an toàn khi chia sẻ giữa các request không?
- [ ] Có thể kiểm thử consumer bằng fake mà không dựng hạ tầng thật không?
- [ ] Có kiểm thử riêng cho từng hàm, chiến lược hoặc nguồn dữ liệu không?
- [ ] Abstraction có giải quyết một nhu cầu thực tế hay chỉ thêm tầng chuyển tiếp?

## Kết luận

Tiêm hàm, chiến lược hoặc nguồn dữ liệu là ba cách đưa dependency vào đúng điểm biến đổi. Hàm phù hợp với một hành vi nhỏ; Strategy phù hợp với thuật toán hoặc nhóm hành vi có thể thay thế; data source phù hợp khi consumer cần dữ liệu từ những nguồn khác nhau. Cả ba đều nên được thiết kế từ nhu cầu của consumer, lắp ráp ở bên ngoài và có cam kết rõ về kết quả, lỗi, trạng thái cùng vòng đời. Chọn abstraction nhỏ nhất đáp ứng nhu cầu giúp thay đổi một chính sách hoặc nguồn dữ liệu mà không kéo logic chính vào chi tiết triển khai, đồng thời giữ code dễ đọc và dễ kiểm thử.
