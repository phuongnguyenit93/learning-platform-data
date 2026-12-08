# Tách đối tượng xử lý khi nhiều trường cùng tồn tại cho một công việc

Một lớp **ShippingQuoteService** phục vụ nhiều chức năng của hệ thống giao hàng, nhưng có một nhóm field chỉ được gán khi gọi **quote()**: **currentZone**, **billableWeightGrams**, **baseFeeCents**, **remoteFeeCents** và **insuranceFeeCents**. Ngoài lần tính báo giá, các field đó không có ý nghĩa. Các phương thức khác của service có thể nhìn thấy chúng trong trạng thái mặc định, chưa khởi tạo hoặc sót lại từ yêu cầu trước.

Đây là dấu hiệu của **Temporary Field (trường tạm thời)**: dữ liệu được đặt ở cấp đối tượng dù **chỉ cần tồn tại trong một phép xử lý, một giai đoạn hoặc một tình huống có điều kiện**. Với nhiều field liên quan cùng tồn tại để hoàn thành **một công việc**, kỹ thuật **Extract Class / Replace Method with Method Object** (còn gọi là **Method Object** hoặc **Calculation Object**) có thể tạo một đối tượng xử lý ngắn hạn, nơi những biến trung gian và các bước tính toán được quản lý cùng nhau.

Tuy nhiên, **không phải cứ có field tạm là phải tạo class**. Nếu chỉ có vài biến và phép tính đơn giản, các **biến cục bộ trong một hàm thuần** thường tốt hơn. Vấn đề cần giải quyết là **vòng đời và quyền sở hữu của trạng thái**, không phải tăng số lượng đối tượng. Cách tiếp cận phù hợp với học phần **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**: nhận diện smell theo ngữ cảnh, dùng test và dữ liệu thay đổi để kiểm chứng, rồi chọn refactoring thay vì sửa máy móc.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện các field chỉ có ý nghĩa trong một lần chạy, không thuộc vòng đời dài hạn của đối tượng.
2. Phân biệt **Temporary Field** với dữ liệu tùy chọn hợp lệ, state của một quy trình nhiều bước, cache và value object.
3. Giải thích rủi ro do **thứ tự gọi phương thức**, **trạng thái nửa khởi tạo**, **dữ liệu sót từ lần trước** và **nhiều yêu cầu dùng chung instance**.
4. Tách một nhóm field cùng phục vụ một công việc thành **đối tượng xử lý sống trong phạm vi một lần gọi** với bất biến và kết quả rõ ràng.
5. So sánh **Extract Class / Method Object** với **Extract Function**, biến cục bộ, hàm thuần, **Introduce Parameter Object** và mô hình state machine.
6. Bảo vệ hành vi bằng test cho kết quả, điều kiện biên, lỗi giữa chừng và các lời gọi xen kẽ.
7. Đánh giá hiệu quả bằng mức độ gắn kết, nơi sở hữu dữ liệu và chi phí sửa đổi; tránh chuyển từ Temporary Field sang **Large Class** hoặc **Data Clumps** mới.

## 2. Temporary Field là gì?

Một field là thuộc tính lưu trong **instance** của đối tượng. Nó thường sống lâu bằng đối tượng, hoặc ít nhất có thể được truy cập trong nhiều lời gọi tới đối tượng. Trong khi đó, một biến cục bộ sống trong phạm vi thực thi hàm. **Temporary Field** đáng nghi khi một biến **chỉ cần trong phép tính ngắn hạn** lại được cất vào trạng thái của một đối tượng sống lâu hơn.

Ví dụ:

~~~ts
class DeliveryFeeService {
  private currentWeightGrams = 0;
  private currentFeeCents = 0;

  calculate(weightGrams: number): number {
    this.currentWeightGrams = weightGrams;
    this.currentFeeCents =
      2_000 + Math.ceil(this.currentWeightGrams / 1_000) * 500;
    return this.currentFeeCents;
  }
}
~~~

Trong ví dụ đơn giản, **currentWeightGrams** và **currentFeeCents** chỉ cần để tính và trả kết quả của **calculate()**. Lưu chúng trong instance không đem lại trách nhiệm rõ ràng. Với một phép tính như vậy, sửa trực tiếp thành biến cục bộ là đủ:

~~~ts
function calculateDeliveryFeeCents(weightGrams: number): number {
  const startedKilograms = Math.ceil(weightGrams / 1_000);
  return 2_000 + startedKilograms * 500;
}
~~~

Hai ví dụ cố ý đơn giản để làm rõ **phạm vi lưu trạng thái**; chúng chưa kiểm tra dữ liệu đầu vào, giới hạn số hoặc chính sách tiền tệ. Trong code thực cần đặt các kiểm tra đó ở biên phù hợp.

### 2.1. Tín hiệu nhận diện

| Dấu hiệu | Điều cần hỏi |
| --- | --- |
| Field chỉ được gán/đọc trong một method | Tại sao không phải biến cục bộ? |
| Nhiều field luôn được gán cùng nhau trước khi gọi một loạt helper | Có đang thiếu một **đối tượng xử lý** có phạm vi riêng? |
| Các field được khởi tạo bằng **null**, **undefined**, **0** hoặc chuỗi rỗng dù đa số method không dùng | Đó có phải trạng thái chưa hợp lệ bị lưu trong instance? |
| Một method chỉ chạy đúng sau khi đã gọi method khác | Có **temporal coupling** (phụ thuộc thứ tự gọi) chưa được diễn đạt bằng API? |
| Sau khi thực hiện, code phải reset nhiều field | Tại sao kết quả của lần trước còn tồn tại trên service? |
| Hai request dùng chung service có thể ghi vào cùng field | Có nguy cơ **lẫn dữ liệu giữa các yêu cầu**? |
| Nhiều helper chỉ đọc các field trung gian của một lần tính | Chúng có phải các bước của cùng một công việc và nên sống gần nhau? |

Không nên chỉ tìm **null field** rồi gắn nhãn smell. Một trường **trackingNumber?** trên Order có thể hợp lệ khi đơn chưa giao; nó thuộc **vòng đời nghiệp vụ** chứ không nhất thiết là Temporary Field.

### 2.2. Một phép thử về vòng đời

Hãy hỏi: **“Nếu tạo một instance mới cho mỗi lần chạy công việc này, những field nào có thể chuyển theo instance đó mà lớp cũ không mất dữ liệu lâu dài?”** Nếu một nhóm field chỉ xuất hiện trong phép tính, không có danh tính độc lập, không cần giữ sau khi trả kết quả và luôn được ghi lại ở lần chạy kế tiếp, chúng có thể là trạng thái tạm của công việc.

Phép thử này không tự chứng minh phải Extract Class. Nó chỉ giúp thấy **vòng đời của field ngắn hơn vòng đời của đối tượng hiện tại**.

## 3. Vì sao nhiều Temporary Field có thể gây khó bảo trì?

### 3.1. Đối tượng có quá nhiều trạng thái không có nghĩa

Giả sử một service có bảy field chỉ phục vụ ba loại tính toán khác nhau. Khi xử lý công việc A, các field của B và C vẫn nằm trên instance, có thể mang giá trị mặc định hoặc giá trị của lần chạy trước. Người bảo trì khó biết **tổ hợp nào hợp lệ**.

Một số field được khai báo **!** (definite assignment assertion của TypeScript) để trình biên dịch không báo chưa khởi tạo, nhưng cú pháp này **không tự bảo đảm runtime rằng field đã được gán**. Việc dùng **!**, **as**, hoặc nullable rộng để che vòng đời không rõ có thể làm tăng rủi ro.

### 3.2. Thứ tự gọi trở thành hợp đồng ngầm

~~~ts
class QuoteSteps {
  private subtotalCents?: number;
  private discountCents?: number;

  setSubtotal(value: number): void {
    this.subtotalCents = value;
  }

  computeDiscount(): void {
    // Giả định setSubtotal() đã được gọi.
    this.discountCents = (this.subtotalCents ?? 0) * 0.1;
  }

  getTotal(): number {
    return (this.subtotalCents ?? 0) -
      (this.discountCents ?? 0);
  }
}
~~~

Người gọi có thể gọi **getTotal()** trước **setSubtotal()** và nhận kết quả **0**, dù chưa hề tính báo giá. Việc dùng **?? 0** che sự thiếu dữ liệu chứ không giải quyết bất biến. Một interface cho phép caller nhảy tùy ý giữa các giai đoạn có thể tạo **temporal coupling**.

### 3.3. Một lần chạy thất bại có thể để lại dấu vết

Nếu hàm gán **currentZone**, tính được **baseFee**, rồi việc nạp cấu hình bảo hiểm thất bại, object có thể còn một phần kết quả. Lần gọi tiếp theo nếu bỏ sót khởi tạo một field, nó có thể dùng nhầm giá trị cũ. Reset trong **finally** chỉ là một biện pháp giảm rủi ro trong một số thiết kế; nó **không sửa được lỗi nhiều yêu cầu cùng truy cập state trước khi reset**, và còn khiến logic phụ thuộc thêm vào việc dọn dẹp.

### 3.4. Tăng rủi ro khi service được tái sử dụng

Trong ứng dụng web, service có thể được quản lý theo **singleton**, request scope hoặc một vòng đời khác của framework. Nếu chứa field làm việc cho từng request nhưng instance được dùng chung, các request bất đồng bộ có thể xen kẽ và **ghi đè state** của nhau. Cần phân biệt: dữ liệu tạm trong **biến cục bộ** của hai lần gọi có phạm vi riêng, còn field **this.currentX** thuộc cùng instance.

## 4. Khi nào nhóm field nên trở thành một đối tượng xử lý?

Một nhóm có thể được tách khi:

1. **Cùng phục vụ một công việc cụ thể**, ví dụ tính báo giá vận chuyển, lập bảng phân bổ thuế hoặc dựng một kế hoạch di chuyển dữ liệu.
2. **Cùng vòng đời ngắn**: sinh ra khi công việc bắt đầu, dùng trong các bước nội bộ, kết thúc khi tạo ra kết quả.
3. Có nhiều **giá trị trung gian liên quan** và phép tính chia thành các bước mang tên nghiệp vụ.
4. Những bước này cần **chung một bộ dữ liệu đầu vào đã được xác thực**, nhưng không cần lộ field cho các phần khác của hệ thống.
5. Đặt chúng ở service lâu dài khiến các method không liên quan nhìn thấy hoặc dựa vào state tạm.
6. Việc tách vẫn **làm rõ** logic thay vì tạo thêm lớp chỉ bọc vài phép gán đơn giản.

Đối tượng xử lý ở đây có thể được gọi là **Calculation Object**, **Method Object**, **Context Object** có kiểm soát hoặc một class mang tên nhiệm vụ. Nó **không nhất thiết** là một Domain Entity có ID, và không phải DTO dùng để trao đổi dữ liệu.

### 4.1. Phân biệt ba cách đặt dữ liệu

| Cách đặt | Phù hợp khi | Rủi ro nếu dùng sai |
| --- | --- | --- |
| **Biến cục bộ trong hàm thuần** | Vài giá trị trung gian, các bước rõ, không cần quản lý trạng thái riêng | Hàm có thể trở thành Long Method nếu quá nhiều nhánh khó đọc |
| **Đối tượng xử lý ngắn hạn** | Nhiều giá trị trung gian liên quan, nhiều phép tính có tên, cùng vòng đời một lần chạy | Có thể thành Data Bag hoặc class rườm rà nếu không có hành vi thật |
| **Field trên service sống lâu** | State thật sự là đặc trưng lâu dài của service, có hợp đồng đồng bộ rõ | Temporary Field, state sót giữa các lượt gọi, phụ thuộc thứ tự, concurrency |

**Không có quy tắc “có bốn field thì Extract Class”.** Số lượng chỉ giúp phát hiện nơi nên điều tra; **ý nghĩa và vòng đời** mới quyết định ranh giới.

## 5. Tình huống xuyên suốt: báo giá giao hàng

Một hệ thống giao hàng cần tính báo giá từ:

- **actualWeightGrams**: khối lượng thực của kiện hàng.
- **volumetricWeightGrams**: khối lượng quy đổi từ thể tích, đã được hệ thống liên quan tính đúng theo chính sách.
- **zone**: vùng giao hàng, trong bài học chỉ có **inner_city** và **remote**.
- **declaredValueCents**: giá trị khai báo để tính phí bảo hiểm, đơn vị là xu.
- **RateCard**: bảng giá có version, phí cơ bản, phí mỗi kilogram bắt đầu, phụ phí vùng xa và tỷ lệ bảo hiểm.

Quy tắc ví dụ: **khối lượng tính cước là số lớn hơn giữa thực và quy đổi**; phí cơ bản bằng **2.000 xu + 500 xu cho mỗi kilogram bắt đầu**; vùng xa cộng **1.500 xu**; bảo hiểm bằng **1% giá trị khai báo, làm tròn lên tới xu gần nhất**. Tổng báo giá bằng tổng các thành phần đó.

Đây là **giả định cho bài học**, không phải biểu giá của hãng vận chuyển thật. Ví dụ chưa tính VAT, phí COD, chiết khấu, hoàn tiền hoặc chuyển đổi tiền tệ. Các giá trị và biểu thức sẽ được giới hạn trong phạm vi an toàn của số nguyên JavaScript.

### 5.1. Dữ liệu và bảng giá được dùng trong ví dụ

~~~ts
type DeliveryZone = "inner_city" | "remote";

type QuoteRequest = Readonly<{
  actualWeightGrams: number;
  volumetricWeightGrams: number;
  zone: DeliveryZone;
  declaredValueCents: number;
}>;

type RateCard = Readonly<{
  version: string;
  baseFeeCents: number;
  perStartedKgCents: number;
  remoteSurchargeCents: number;
  insuranceRateBasisPoints: number;
}>;

type ShippingQuote = Readonly<{
  billableWeightGrams: number;
  baseFeeCents: number;
  remoteFeeCents: number;
  insuranceFeeCents: number;
  totalCents: number;
  rateVersion: string;
}>;

const rateV1: RateCard = Object.freeze({
  version: "v1",
  baseFeeCents: 2_000,
  perStartedKgCents: 500,
  remoteSurchargeCents: 1_500,
  insuranceRateBasisPoints: 100 // 100/10.000 = 1%.
});

interface RateProvider {
  load(): Promise<RateCard>;
}

class StaticRateProvider implements RateProvider {
  async load(): Promise<RateCard> {
    return rateV1;
  }
}
~~~

**RateProvider** là một ranh giới có thể cần thiết nếu bảng giá thực sự được nạp từ cấu hình hoặc dịch vụ khác. Nếu bảng giá luôn là hằng số tĩnh trong một hàm nội bộ, không nhất thiết phải tạo interface; ta dùng nó ở đây để minh họa một **điểm await có thực**.

### 5.2. Hai yêu cầu cần cho kết quả khác nhau

| Yêu cầu | Khối lượng tính cước | Phí cơ bản | Vùng xa | Bảo hiểm | Tổng |
| --- | ---: | ---: | ---: | ---: | ---: |
| A: remote, 1.800 g, quy đổi 1.600 g, khai báo 80.000 xu | 1.800 g | 3.000 | 1.500 | 800 | **5.300 xu** |
| B: inner_city, 900 g, quy đổi 1.100 g, không bảo hiểm | 1.100 g | 3.000 | 0 | 0 | **3.000 xu** |

Hai yêu cầu không có trạng thái làm việc chung. Service có thể được gọi đồng thời với A và B, và kết quả của A **không được phụ thuộc** vào việc B đã gọi ở thời điểm nào.

## 6. Phản ví dụ: giữ trạng thái làm việc trên một service dùng chung

Phiên bản sau cố tình lưu các giá trị trung gian vào instance:

~~~ts
class MutableShippingQuoteService {
  private currentZone: DeliveryZone = "inner_city";
  private billableWeightGrams = 0;
  private declaredValueCents = 0;
  private baseFeeCents = 0;
  private remoteFeeCents = 0;
  private insuranceFeeCents = 0;

  constructor(private readonly rates: RateProvider) {}

  async quote(request: QuoteRequest): Promise<ShippingQuote> {
    this.currentZone = request.zone;
    this.billableWeightGrams = Math.max(
      request.actualWeightGrams,
      request.volumetricWeightGrams
    );
    this.declaredValueCents = request.declaredValueCents;

    const rate = await this.rates.load();
    this.baseFeeCents = rate.baseFeeCents +
      Math.ceil(this.billableWeightGrams / 1_000) *
        rate.perStartedKgCents;
    this.remoteFeeCents = this.currentZone === "remote"
      ? rate.remoteSurchargeCents
      : 0;
    this.insuranceFeeCents = Math.ceil(
      this.declaredValueCents *
        rate.insuranceRateBasisPoints / 10_000
    );

    return {
      billableWeightGrams: this.billableWeightGrams,
      baseFeeCents: this.baseFeeCents,
      remoteFeeCents: this.remoteFeeCents,
      insuranceFeeCents: this.insuranceFeeCents,
      totalCents: this.baseFeeCents +
        this.remoteFeeCents + this.insuranceFeeCents,
      rateVersion: rate.version
    };
  }
}
~~~

Đây là ví dụ **thiết kế không an toàn**. Ngoài việc thiếu validation ở biên, vấn đề là **bảy field phục vụ một phép quote** được để lại trên service và có thể bị ghi từ các lời gọi khác. Một lời gọi nạp bảng giá bằng **await**, tạo cơ hội cho lời gọi thứ hai cập nhật các field đó.

### 6.1. Thứ tự xen kẽ gây lẫn dữ liệu

~~~mermaid
sequenceDiagram
    participant A as Quote A (remote)
    participant S as Cùng một service
    participant B as Quote B (inner_city)
    A->>S: Gán zone=remote, weight=1800, insured=80000
    A->>S: await rates.load()
    B->>S: Gán zone=inner_city, weight=1100, insured=0
    B->>S: await rates.load()
    S-->>A: A tiếp tục nhưng đọc field của B
    S-->>B: B tiếp tục với field của B
~~~

Trong một event loop Node.js, đoạn code trước **await** của A chạy xong rồi đến B; cả hai continuation có thể tiếp tục sau khi B đã gán state. **Không cần hai thread thực thi song song** để tạo race condition logic.

### 6.2. Test đặc trưng cho lỗi

~~~ts
import assert from "node:assert/strict";

const bad = new MutableShippingQuoteService(
  new StaticRateProvider()
);

const requestA: QuoteRequest = {
  zone: "remote",
  actualWeightGrams: 1_800,
  volumetricWeightGrams: 1_600,
  declaredValueCents: 80_000
};

const requestB: QuoteRequest = {
  zone: "inner_city",
  actualWeightGrams: 900,
  volumetricWeightGrams: 1_100,
  declaredValueCents: 0
};

const [badA, badB] = await Promise.all([
  bad.quote(requestA),
  bad.quote(requestB)
]);

assert.equal(badA.totalCents, 3_000); // Sai: A phải là 5.300.
assert.equal(badB.totalCents, 3_000); // Đúng cho riêng B.
~~~

Test này **cố ý chứng minh hành vi sai**, không phải tiêu chuẩn chấp nhận sản phẩm. Với **StaticRateProvider.load()** trả Promise, mỗi lời gọi **quote()** sẽ tạm dừng tại **await**; vì hai lời gọi được bắt đầu liên tiếp trước khi continuation chạy, A có thể đọc các field đã bị B ghi đè. Khi sửa, kỳ vọng đúng là **A = 5.300** và **B = 3.000**, không phụ thuộc thứ tự.

**Lỗi Temporary Field ở đây còn là rủi ro concurrency**. Nhưng ngay cả service chỉ phục vụ tuần tự cũng có thể gặp lỗi nếu một nhánh không ghi lại field, hoặc một lần chạy thất bại để lại dữ liệu cũ. Vì vậy, cách tổ chức tốt nên phù hợp với **vòng đời một lần tính**, không chỉ thêm mutex để chữa ví dụ trên.

## 7. Xác định ranh giới mới: công việc báo giá, không phải trạng thái service

Ta có thể phân chia trách nhiệm như sau:

| Thành phần | Trách nhiệm | Vòng đời |
| --- | --- | --- |
| **ShippingQuoteService** | Nhận yêu cầu, nạp bảng giá, gọi bộ tính, trả kết quả | Có thể được tái sử dụng qua nhiều request |
| **RateProvider** | Cung cấp bảng giá theo hợp đồng, version và cơ chế tải | Tùy hạ tầng; không chứa state làm việc của từng quote |
| **ShippingQuoteCalculation** | Gom **các giá trị trung gian của đúng một phép tính** và các bước tính phí | Chỉ trong một lần tính |
| **QuoteRequest** | Mang dữ liệu đã được parse từ bên ngoài, có ngữ nghĩa đầu vào | Theo request |
| **ShippingQuote** | Giá trị kết quả của một phép tính, dùng để hiển thị hoặc chốt theo quy trình | Theo kết quả |

~~~mermaid
flowchart TD
    A["Request A"] --> S["ShippingQuoteService"]
    B["Request B"] --> S
    S --> P["RateProvider"]
    S --> CA["ShippingQuoteCalculation A"]
    S --> CB["ShippingQuoteCalculation B"]
    CA --> RA["ShippingQuote A"]
    CB --> RB["ShippingQuote B"]
~~~

Sơ đồ cho thấy **A và B có đối tượng tính riêng**. Bảng giá được nạp qua một hợp đồng, nhưng state tính của hai yêu cầu không nằm trên service dùng chung. **Calculation Object không cần đăng ký singleton hoặc sống trong dependency injection container**; nó thường được tạo bên trong lời gọi để giữ các giá trị trung gian gần hành vi của chúng.

## 8. Tách một Calculation Object có hợp đồng rõ

Với trường hợp nhiều bước tính và nhiều giá trị trung gian, có thể dùng một class xử lý ngắn hạn. Trước khi tính, ta cần kiểm tra dữ liệu đầu vào và bảng giá bằng **các ngưỡng phù hợp từng loại giá trị**. Không nên áp một giới hạn số học chung lên cả phí cơ bản, phí theo kilogram và tỷ lệ bảo hiểm: chúng có đơn vị và miền giá trị khác nhau.

### 8.1. Kiểm tra đầu vào và bảng giá

Đầu tiên là bộ kiểm tra bảng giá của ví dụ:

~~~ts
function assertRateCard(rate: RateCard): void {
  if (typeof rate.version !== "string" || !rate.version.trim()) {
    throw new Error("INVALID_RATE_VERSION");
  }
  if (
    !Number.isSafeInteger(rate.baseFeeCents) ||
    rate.baseFeeCents < 0 ||
    rate.baseFeeCents > 1_000_000 ||
    !Number.isSafeInteger(rate.perStartedKgCents) ||
    rate.perStartedKgCents < 0 ||
    rate.perStartedKgCents > 1_000 ||
    !Number.isSafeInteger(rate.remoteSurchargeCents) ||
    rate.remoteSurchargeCents < 0 ||
    rate.remoteSurchargeCents > 1_000_000 ||
    !Number.isSafeInteger(rate.insuranceRateBasisPoints) ||
    rate.insuranceRateBasisPoints < 0 ||
    rate.insuranceRateBasisPoints > 1_000
  ) {
    throw new Error("INVALID_RATE_CARD");
  }
}
~~~

Tiếp theo, kiểm tra một yêu cầu báo giá. Các giới hạn số nguyên dương được đặt riêng cho khối lượng, còn giá trị khai báo cho phép bằng **0**:

~~~ts
function assertQuoteRequest(request: QuoteRequest): void {
  if (request.zone !== "inner_city" && request.zone !== "remote") {
    throw new Error("INVALID_ZONE");
  }
  for (const weight of [
    request.actualWeightGrams,
    request.volumetricWeightGrams
  ]) {
    if (
      !Number.isSafeInteger(weight) ||
      weight <= 0 ||
      weight > 1_000_000
    ) {
      throw new Error("INVALID_WEIGHT");
    }
  }
  if (
    !Number.isSafeInteger(request.declaredValueCents) ||
    request.declaredValueCents < 0 ||
    request.declaredValueCents > 100_000_000
  ) {
    throw new Error("INVALID_DECLARED_VALUE");
  }
}
~~~

Các giới hạn là giả định trong bài để kết quả phép nhân còn nằm trong **Number.MAX_SAFE_INTEGER**. Trong dự án thật phải có ràng buộc từ nghiệp vụ và đơn vị tiền; nếu cần số lớn, dùng kiểu tiền/số nguyên phù hợp. Không được truyền string từ JSON rồi ép thành **QuoteRequest** bằng **as** và nghĩ dữ liệu đã được kiểm tra: parser runtime vẫn là trách nhiệm ở biên.

### 8.2. Đối tượng xử lý chỉ sống trong một lần tính

~~~ts
class ShippingQuoteCalculation {
  private readonly billableWeightGrams: number;
  private readonly baseFeeCents: number;
  private readonly remoteFeeCents: number;
  private readonly insuranceFeeCents: number;

  private constructor(
    request: QuoteRequest,
    private readonly rate: RateCard
  ) {
    this.billableWeightGrams = Math.max(
      request.actualWeightGrams,
      request.volumetricWeightGrams
    );
    this.baseFeeCents =
      rate.baseFeeCents +
      Math.ceil(this.billableWeightGrams / 1_000) *
        rate.perStartedKgCents;
    this.remoteFeeCents = request.zone === "remote"
      ? rate.remoteSurchargeCents
      : 0;
    this.insuranceFeeCents = Math.ceil(
      request.declaredValueCents *
        rate.insuranceRateBasisPoints / 10_000
    );
  }

  static calculate(
    request: QuoteRequest,
    rate: RateCard
  ): ShippingQuote {
    assertQuoteRequest(request);
    assertRateCard(rate);
    const calculation = new ShippingQuoteCalculation(request, rate);
    return calculation.buildResult();
  }

  private buildResult(): ShippingQuote {
    const totalCents = this.baseFeeCents +
      this.remoteFeeCents + this.insuranceFeeCents;

    return Object.freeze({
      billableWeightGrams: this.billableWeightGrams,
      baseFeeCents: this.baseFeeCents,
      remoteFeeCents: this.remoteFeeCents,
      insuranceFeeCents: this.insuranceFeeCents,
      totalCents,
      rateVersion: this.rate.version
    });
  }
}

class ShippingQuoteService {
  constructor(private readonly rates: RateProvider) {}

  async quote(request: QuoteRequest): Promise<ShippingQuote> {
    const rate = await this.rates.load();
    return ShippingQuoteCalculation.calculate(request, rate);
  }
}
~~~

**ShippingQuoteCalculation** tạo bốn giá trị trung gian có quan hệ, dùng chúng để lập **một kết quả**, rồi không cần giữ instance sau khi hàm trả về. Service vẫn có thể tái sử dụng nhưng **không sở hữu field của từng lượt quote**.

Ở thiết kế này:

- **Vòng đời state được thu hẹp:** một Calculation Object được tạo cho một phép tính.
- **Dữ liệu đầu vào và rate được kiểm tra** trước khi tạo ra các giá trị trung gian.
- Các field dẫn xuất được gán trong constructor rồi không thay đổi; không có setter cho caller.
- **RateCard.version** xuất hiện trong kết quả, giúp biết kết quả được tính với bảng giá nào.
- **ShippingQuote** là snapshot chứa các giá trị nguyên thủy, đóng băng ở runtime cấp nông; consumer không thể làm thay đổi calculation đã kết thúc.
- **ShippingQuoteService** vẫn điều phối I/O; bộ tính không phụ thuộc vào database hoặc HTTP.

### 8.3. Vì sao dùng private constructor và static calculate?

Caller không thể tự tạo một Calculation Object nửa chừng rồi gọi **buildResult()** trước khi mọi giá trị trung gian được xác định. Cửa vào **calculate()** kiểm tra hợp đồng và chỉ trả kết quả hoàn chỉnh. Các bước kiểm tra là **bất biến cấu trúc và số học** của ví dụ, không phải quyền gửi hàng hoặc nghiệp vụ chốt giá.

Ở hệ thống thật, nhiều phần tính có thể có tên riêng, chẳng hạn **calculateBillableWeight**, **calculateRemoteSurcharge**, **calculateInsuranceFee**. Chỉ nên tạo các method nếu tên của chúng làm rõ quy tắc và không khiến người đọc phải nhảy liên tục giữa những helper một dòng.

### 8.4. Không nhầm Calculation Object với Entity

Một đối tượng **ShippingQuoteCalculation** không cần **calculationId**, repository, trạng thái **created/finished**, hay tuổi thọ lâu hơn phép tính. Nó là **công cụ nội bộ của một lần thực hiện**, không phải bản ghi báo giá đã được doanh nghiệp chấp thuận.

Nếu quy trình nghiệp vụ cần lưu một **Quote** có ID, thời hạn hiệu lực, phê duyệt và lịch sử, đó có thể là **Entity** khác. Calculation Object chỉ tạo ra **giá trị đầu ra** để một luồng nghiệp vụ quyết định có lưu hay chốt giá không.

## 9. Test phiên bản sau: kết quả độc lập và bất biến

Với **rateV1**, **requestA**, **requestB** từ các phần trước, các test chấp nhận hành vi đúng:

~~~ts
const service = new ShippingQuoteService(
  new StaticRateProvider()
);

const [quoteA, quoteB] = await Promise.all([
  service.quote(requestA),
  service.quote(requestB)
]);

assert.deepEqual(quoteA, {
  billableWeightGrams: 1_800,
  baseFeeCents: 3_000,
  remoteFeeCents: 1_500,
  insuranceFeeCents: 800,
  totalCents: 5_300,
  rateVersion: "v1"
});
assert.deepEqual(quoteB, {
  billableWeightGrams: 1_100,
  baseFeeCents: 3_000,
  remoteFeeCents: 0,
  insuranceFeeCents: 0,
  totalCents: 3_000,
  rateVersion: "v1"
});
~~~

Test dùng chung một instance **ShippingQuoteService** nhưng mỗi lần gọi tạo Calculation Object riêng. Không cần khóa toàn service để tránh hai quote đọc nhầm field làm việc, vì các field đó không còn nằm trên service.

### 9.1. Test validation và điều kiện biên

~~~ts
assert.throws(
  () => ShippingQuoteCalculation.calculate({
    ...requestA,
    actualWeightGrams: -1
  }, rateV1),
  /INVALID_WEIGHT/
);

assert.throws(
  () => ShippingQuoteCalculation.calculate({
    ...requestA,
    declaredValueCents: Number.NaN
  }, rateV1),
  /INVALID_DECLARED_VALUE/
);

assert.throws(
  () => ShippingQuoteCalculation.calculate(requestA, {
    ...rateV1,
    insuranceRateBasisPoints: -100
  }),
  /INVALID_RATE_CARD/
);

const exactKilogram = ShippingQuoteCalculation.calculate({
  zone: "inner_city",
  actualWeightGrams: 1_000,
  volumetricWeightGrams: 1_000,
  declaredValueCents: 0
}, rateV1);
assert.equal(exactKilogram.baseFeeCents, 2_500);
~~~

Ở đúng **1.000 g**, phí phần trọng lượng là một kilogram bắt đầu; ở **1.001 g** sẽ là hai. Test nên bao phủ hai phía ngưỡng, giá trị bảo hiểm không chia hết cho 100, các kiểu dữ liệu không hợp lệ từ biên và bảng giá không đúng schema.

### 9.2. Test nhiều lần gọi tuần tự và xen kẽ

Hãy thử gọi **A → B → A** trên cùng service: kết quả A lần hai phải giống A lần đầu nếu bảng giá và dữ liệu đầu vào không đổi. Với nhiều request đồng thời, cần test **A và B xen kẽ trước/sau điểm await**, không chỉ một lần **Promise.all** tình cờ vượt qua.

Với version rate được nạp từ nguồn động, kết quả có thể khác theo **version hợp lệ**. Khi đó test cần cố định rate hoặc kiểm tra **mỗi kết quả nhất quán với rateVersion của chính nó**, chứ không đòi mọi request dùng cùng version bằng mọi giá.

### 9.3. Test này không chứng minh toàn hệ thống an toàn đồng thời

Calculation Object ngắn hạn giảm **shared mutable state trong service**, nhưng RateProvider có thể vẫn dùng cache mutable; bảng giá có thể thay đổi giữa các request; repository ghi dữ liệu chốt giá có thể gặp lost update. Những vấn đề đó cần kiểm chứng ở **nguồn dữ liệu tương ứng**, không mặc nhiên biến mất vì tách class.

## 10. Khi nào hàm thuần và biến cục bộ còn tốt hơn?

Trong ví dụ hiện tại, Calculation Object chỉ có bốn phép tính. Nếu chúng vẫn ngắn, ít phụ thuộc lẫn nhau và không có giai đoạn đáng đặt tên, một **hàm thuần** có thể rõ ràng hơn:

~~~ts
function calculateShippingQuote(
  request: QuoteRequest,
  rate: RateCard
): ShippingQuote {
  assertQuoteRequest(request);
  assertRateCard(rate);

  const weight = Math.max(
    request.actualWeightGrams,
    request.volumetricWeightGrams
  );
  const base = rate.baseFeeCents +
    Math.ceil(weight / 1_000) * rate.perStartedKgCents;
  const remote = request.zone === "remote"
    ? rate.remoteSurchargeCents
    : 0;
  const insurance = Math.ceil(
    request.declaredValueCents *
      rate.insuranceRateBasisPoints / 10_000
  );

  return Object.freeze({
    billableWeightGrams: weight,
    baseFeeCents: base,
    remoteFeeCents: remote,
    insuranceFeeCents: insurance,
    totalCents: base + remote + insurance,
    rateVersion: rate.version
  });
}
~~~

Hàm này **đạt cùng kết quả** và cũng không chia sẻ field tạm. Nó còn ít cấu trúc hơn và dễ kiểm thử. Đây là một lựa chọn **tốt nếu bốn bước vẫn đơn giản**. Không nên khẳng định Method Object luôn tốt hơn hàm thuần: lựa chọn phụ thuộc vào số lượng bước, độ dài luồng, mức tái sử dụng và **khả năng đọc hiểu của nhóm**.

### 10.1. Tiêu chí ưu tiên hàm thuần

- Các giá trị trung gian dễ hiểu và được dùng trong một biểu thức/đoạn ngắn.
- Không cần một nhóm method cùng truy cập state nội bộ của phép tính.
- Không có vòng đời nhiều bước cần bảo vệ.
- Đặt tên biến cục bộ đã làm rõ logic.
- Việc tạo class sẽ chỉ thêm constructor, getter và nhiều lần điều hướng file.

### 10.2. Tiêu chí ưu tiên Method Object

- Công việc có nhiều **giai đoạn có nghĩa** và các giá trị trung gian liên quan.
- Trích tất cả bước thành hàm với danh sách tham số dài sẽ làm xuất hiện **Data Clumps** và thay đổi rải rác.
- Có một nhóm bất biến liên quan đến **kết quả trong phạm vi phép tính**.
- Muốn chia phương thức để giảm Long Method nhưng vẫn **giữ data-flow dễ theo dõi** trong một chủ sở hữu.
- Đối tượng có tên nghiệp vụ phù hợp, vòng đời rõ và **không bị chia sẻ giữa nhiều request**.

**Extract Method Object là kỹ thuật tùy chọn, không phải mục tiêu tự thân.** Nếu một hàm thuần ngắn hơn, an toàn hơn và dễ đọc hơn, hãy dùng hàm thuần.

## 11. Cẩn trọng với phương án “gom field vào Context”

Một refactoring có vẻ nhanh là tạo một **QuoteContext** với setter công khai:

~~~ts
type QuoteContext = {
  request?: QuoteRequest;
  rate?: RateCard;
  weight?: number;
  base?: number;
  insurance?: number;
  total?: number;
};

function beginCalculation(context: QuoteContext): void {
  context.weight = Math.max(
    context.request?.actualWeightGrams ?? 0,
    context.request?.volumetricWeightGrams ?? 0
  );
}
~~~

Vấn đề là object **có thể tồn tại ở nhiều trạng thái thiếu dữ liệu**, method phải đoán trường nào đã được gán, và caller vẫn có thể thay đổi context theo thứ tự tùy ý. Nếu context sống trong service singleton, lỗi chia sẻ trạng thái vẫn không hết.

**Introduce Parameter Object** chỉ giúp nhóm dữ liệu đầu vào có ý nghĩa đi cùng nhau; nó **không tự bảo đảm** bất biến hay vòng đời xử lý. **Calculation Object** mang ý nghĩa mạnh hơn khi nó sở hữu quy trình tạo kết quả, không cho caller thao tác trực tiếp các state nửa hoàn chỉnh.

### 11.1. Context mutable có bao giờ hợp lý?

Có thể, chẳng hạn một trình biên dịch có **CompilationContext** chứa bảng ký hiệu và trạng thái phân tích cho **một lần biên dịch**, với vòng đời và quyền ghi được kiểm soát. Nhưng nếu context dùng chung toàn hệ thống, hoặc được truyền khắp module như một túi mọi thứ, nó có thể gây **Large Class, Feature Envy, temporal coupling**.

Hãy hỏi: **context có vòng đời rõ, có chủ sở hữu cập nhật và hợp đồng sử dụng được kiểm chứng không?** Nếu không, đổi nhiều field từ class cũ sang context mới chỉ **di chuyển smell**.

### 11.2. Tránh đối tượng xử lý trở thành state machine mơ hồ

Một class có các method công khai **prepare()**, **load()**, **compute()**, **finish()** nhưng không cấm thứ tự sai có thể tệ không kém lớp ban đầu. Nếu quy trình có nhiều giai đoạn thực sự cần được quan sát bên ngoài, cân nhắc **mô hình trạng thái rõ**, constructor/factory theo giai đoạn hoặc một API cấp cao thực hiện toàn bộ công việc.

## 12. Phân biệt Temporary Field với trạng thái nghiệp vụ có điều kiện

Không nên xóa mọi field chỉ được dùng ở một số giai đoạn. Một **Order** có thể có **trackingNumber** chỉ sau khi đã giao; một **Job** có thể có **completedAt** chỉ sau khi hoàn thành; một **Upload** có thể có **checksum** sau khi kiểm tra xong. Chúng có thể là **trạng thái lâu dài của đối tượng và vòng đời nghiệp vụ**, không phải biến trung gian của một phép tính.

| Thuộc tính | Temporary Field đáng nghi | Field có điều kiện hợp lệ |
| --- | --- | --- |
| Lý do tồn tại | Phục vụ một lần chạy method hoặc thuật toán | Phản ánh giai đoạn, trạng thái hay sự kiện thật của entity |
| Cần giữ sau lần chạy? | Thường không | Có thể cần lưu, đọc lại hoặc audit |
| Giá trị từ lần trước có ích? | Thường là nhiễu hoặc rủi ro | Có thể là thông tin nghiệp vụ |
| Quy tắc hợp lệ | Phụ thuộc các bước tính trong một invocation | Thuộc state machine/bất biến của thực thể |
| Hướng xử lý | Biến cục bộ, Calculation Object ngắn hạn | Giữ field nhưng bảo vệ chuyển trạng thái bằng API |

Ví dụ **trackingNumber** được lưu cùng đơn hàng sau khi giao không nên dời sang một Calculation Object rồi bỏ đi khi phép tính kết thúc. Ngược lại, **temporarySurcharge** chỉ dùng trong một phép báo giá không nên ở lại trên entity Order nếu nó chưa phải giá đã chốt.

### 12.1. Cache và lazy-loaded field

Một field **cachedRate** có thể được khởi tạo lần đầu khi cần và được dùng lại để giảm I/O. Đó có thể là **cache hợp lệ**, nhưng cần có **hợp đồng invalidation, thời hạn hiệu lực, đồng bộ và version**. Nếu chỉ dùng giá trị giữa hai bước của một lần quote, gọi nó là cache không đủ để biện minh cho việc giữ trong instance.

### 12.2. Field chỉ được dùng trong xử lý lỗi

Một field ghi nhận **lastError** có thể có ý nghĩa với một Job có lịch sử lỗi; nhưng nếu service singleton lưu **lastError** của “request hiện tại” thì rất dễ bị lẫn giữa người dùng. Hãy phân biệt **thông tin trạng thái lâu dài của job** với **biến tạm của một lần retry**.

## 13. Không bỏ qua concurrency và tác dụng phụ

### 13.1. Mỗi lần gọi có state riêng nhưng nguồn dữ liệu có thể vẫn chung

Việc tách **ShippingQuoteCalculation** làm cho các phép tính độc lập trong bộ nhớ. Tuy nhiên, **RateProvider** có thể trả một object mutable dùng chung, hoặc một price engine khác thay đổi bảng giá giữa chừng. **Readonly** của TypeScript chỉ bảo vệ tại compile-time; nếu bảng giá phải là một snapshot, tầng nguồn cung cấp cần bảo đảm sự nhất quán/version theo hợp đồng.

Nếu phép tính cần tải nhiều nguồn giá khác nhau, cần định nghĩa chúng có phải cùng một **phiên bản chính sách** không. Không nên chỉ tạo nhiều Calculation Object rồi tin rằng snapshot từ các thời điểm khác nhau tự nhất quán.

### 13.2. Calculation Object không có nghĩa mọi tác vụ phải đồng bộ

Đối tượng xử lý có thể điều phối các bước async nếu nó **chỉ được sở hữu bởi một invocation** và đảm bảo mọi bước diễn ra theo thứ tự hợp lệ. Nhưng giữ một đối tượng async nhiều giai đoạn dễ tạo state nửa khởi tạo, nên hãy cân nhắc:

- **Nạp toàn bộ đầu vào cần thiết trước khi tạo object tính**, như ví dụ.
- Chỉ xuất kết quả cuối qua API có kiểm tra.
- Không chia sẻ instance tính giữa các request.
- Xử lý cancellation và exception mà không để lại tài nguyên hoặc side effect.
- Nếu ghi database hoặc gọi hệ thống ngoài, đặt **transaction/retry** ở ranh giới có trách nhiệm.

### 13.3. Tránh dọn state sau await như một phép chữa chung

~~~ts
// Ý tưởng chưa đủ an toàn nếu instance được chia sẻ.
async function unsafeWithReset(): Promise<void> {
  try {
    // Ghi this.currentRequest, await I/O, dùng field tạm.
  } finally {
    // Reset field về null sau khi xong.
  }
}
~~~

Hai lời gọi có thể xen kẽ **trước khi finally chạy**; lời gọi A reset field trong khi B còn cần chúng. Do đó **finally** hữu ích để giải phóng tài nguyên đúng chủ sở hữu, nhưng không thay thế việc thu hẹp state xuống phạm vi một invocation.

## 14. Bảo vệ bất biến và hợp đồng khi refactoring

Một refactoring thuần phải **giữ hành vi đã được chấp nhận**: cùng yêu cầu và bảng giá thì cùng kết quả, lỗi hợp lệ vẫn có ý nghĩa tương đương, không phát thêm side effect. Việc phát hiện code cũ thiếu validation không tự cho phép thay đổi toàn bộ hợp đồng trong cùng một PR.

### 14.1. Characterization test và test kỳ vọng mới

Trước khi di chuyển code, viết test đặc trưng cho:

- Giá bình thường, giá trị biên (đúng 1 kg, trên 1 kg một gram).
- Vùng xa, vùng nội thành và bảo hiểm bằng 0.
- Kết quả khi RateProvider thất bại.
- Nhiều lời gọi tuần tự A → B → A.
- Nhiều lời gọi đồng thời A và B trên cùng instance.
- Đầu vào không hợp lệ từ API, dữ liệu rate không hợp lệ.

**Characterization test** ghi lại hệ thống hiện thực sự làm gì. Nếu nó chứng minh một bug như A nhận giá của B, hãy giữ test đó để giải thích nguyên nhân nhưng **đổi thành test chấp nhận hành vi đúng** khi sửa bug. Không nên khóa bug trong bộ test hồi quy dài hạn như một tính năng bắt buộc giữ.

### 14.2. Hành vi lỗi và tính nguyên tử

Đặt các phép tính và validation trong Calculation Object có thể bảo vệ **kết quả không bị trả về ở trạng thái thiếu thông tin**, nhưng nếu trước đó đã gọi cổng thanh toán hoặc ghi báo giá, lỗi giữa chừng cần cơ chế rollback hoặc bù trừ riêng. Hãy xác định **đối tượng chỉ tính trong bộ nhớ** hay **quy trình có side effect** trước khi chọn ranh giới.

### 14.3. Quy tắc tiền và đơn vị

Các ví dụ dùng **số nguyên xu** và **gram**, có giới hạn số và tỷ lệ theo **basis points**. Khi làm tròn lên bảo hiểm, ví dụ dùng **Math.ceil()** theo hợp đồng giả định. Chính sách thật có thể dùng cách làm tròn khác, giá theo nhóm vùng, thuế hoặc tỷ giá; không nên biến refactoring Temporary Field thành một thay đổi chính sách giá không được phê duyệt.

## 15. Quy trình tách đối tượng xử lý từng bước

### Bước 1. Khoanh đúng một công việc

Chọn **quote()** thay vì toàn bộ ShippingQuoteService. Liệt kê field nào chỉ dùng khi quote, nơi nào ghi/đọc chúng và caller có dựa vào giá trị còn sót sau khi quote hay không.

### Bước 2. Xác định vòng đời và chủ sở hữu từng field

Phân loại:

- Đầu vào đã được kiểm chứng (**QuoteRequest**).
- Cấu hình/bảng giá độc lập (**RateCard**).
- Giá trị trung gian của một lần tính (**billableWeightGrams**, **remoteFeeCents**).
- Kết quả có thể được lưu/chốt (**ShippingQuote**).

Không gộp các loại trên vào một context mutable toàn cục.

### Bước 3. Chốt quy tắc và test hiện tại

Ghi công thức, đơn vị, làm tròn, điều kiện lỗi, thứ tự side effect và hành vi khi RateProvider thất bại. Viết characterization test cho luồng cũ và test tái hiện lẫn state.

### Bước 4. Chọn thay đổi nhỏ nhất

Nếu chỉ có vài biến và một phép tính, **chuyển thành local variables / pure function**. Nếu nhiều bước phối hợp qua một nhóm giá trị trung gian, cân nhắc **Extract Class / Method Object**. Nếu nhóm chỉ là bộ tham số đầu vào lặp, **Introduce Parameter Object** có thể đủ.

### Bước 5. Tạo đối tượng ngắn hạn với API cấp cao

Thiết kế **ShippingQuoteCalculation.calculate(request, rate)** tạo object, kiểm tra dữ liệu, tính các phần và trả snapshot. Không để caller tạo một instance chưa sẵn sàng rồi set field theo thứ tự tùy ý.

### Bước 6. Chuyển các bước tính và loại field cũ

Đưa các phép tính thuộc cùng nhiệm vụ sang object hoặc hàm mới. Chuyển service chỉ còn điều phối I/O. Khi các caller đã đổi và test đạt, xóa field làm việc của service; không để **hai nguồn state** cùng tồn tại lâu dài.

### Bước 7. Kiểm tra concurrency, lỗi và dữ liệu cũ

Gọi nhiều request trên cùng service, thử exception sau await, RateCard khác version, đầu vào lỗi, serialization và nơi lưu kết quả. Nếu có DB, cần integration test cho ghi concurrent và giao dịch; kiểm thử object thuần không đủ.

### Bước 8. Đánh giá tổng thể sau thay đổi

Một người mới đọc có biết **giá trị trung gian sống ở đâu**, khi nào được tạo và ai sở hữu quy tắc không? Số đường ghi field có giảm không? Logic có dễ test hơn không? Nếu phải thêm nhiều getter/setter hoặc nhiều lớp trung gian chỉ chuyển tiếp, xem lại.

## 16. Trường hợp không nên tách Method Object

| Bối cảnh | Vì sao không cần hoặc cần thận trọng |
| --- | --- |
| Một phép tính thuần có ba biến cục bộ | Tạo class thường làm tăng công đọc hiểu |
| Field là trạng thái vòng đời thực của Order/Job | Chuyển sang object tính ngắn hạn có thể làm mất dữ liệu cần lưu |
| Một cache có hợp đồng hiệu lực và đồng bộ rõ | Cần kiểm tra cache, không tự xóa chỉ vì field đôi lúc rỗng |
| Một protocol nhiều giai đoạn thực sự cần state machine | Phải mô hình hóa các trạng thái được phép, không chỉ tách class |
| Các field không có cùng lý do thay đổi | Gom vào một class có thể tạo **Large Class** mới |
| Context chỉ dùng để chuyển tham số qua nhiều tầng | Parameter Object có thể đủ; Method Object chưa có hành vi đáng sở hữu |
| Một bước cần transaction hoặc gọi hệ thống ngoài | Không nên đưa toàn bộ hạ tầng vào Calculation Object chỉ để “gom một việc” |

**Tách class không phải kết quả bắt buộc**. Mục tiêu là vòng đời state tương xứng với công việc và trách nhiệm dễ hiểu. Đôi khi giảm field bằng **Extract Function** với local variables là giải pháp tốt nhất.

## 17. Liên hệ với các code smell khác

| Code smell | Liên hệ với Temporary Field | Câu hỏi kiểm chứng |
| --- | --- | --- |
| **Long Method** | Nhiều biến trung gian có thể xuất hiện vì một thuật toán dài được chia thành các bước khó theo dõi | Method Object có làm luồng rõ hơn so với biến cục bộ và hàm thuần không? |
| **Large Class** | Một service chứa hàng chục field của nhiều phép xử lý không liên quan | Mỗi nhóm field có đúng một công việc và vòng đời riêng không? |
| **Duplicate Code** | Nhiều nơi cùng tính phụ phí, làm tròn hoặc xử lý trạng thái tạm | Chúng có thực sự cùng chính sách không, hay là những công thức giống cú pháp? |
| **Feature Envy** | Helper bên ngoài đọc/sửa nhiều field tạm của service để hoàn thành phép tính | Có nên đặt logic gần các giá trị thuộc một Calculation Object không? |
| **Shotgun Surgery** | Thay một bước tính phải sửa field trên service, helper, reset và nhiều caller | Có thể khoanh nguồn thay đổi trong một đối tượng xử lý không? |

Ví dụ, nếu sau khi Extract Class, **ShippingQuoteService** vẫn giữ field **currentZone**, còn **ShippingQuoteCalculation** cũng giữ **zone** và một helper khác tự tính **remoteFee**, thì trách nhiệm vẫn bị phân tán. Refactoring chỉ thành công khi **nguồn sở hữu dữ liệu trung gian và chính sách tính cước được làm rõ**.

### 17.1. Không chuyển Temporary Field thành Data Class

Một class chỉ có field public và không có quy tắc tạo kết quả có thể làm vấn đề tệ hơn: service cũ bớt field nhưng caller được sửa chúng tùy ý. **Calculation Object** nên có những phép biến đổi rõ và API không cho tạo kết quả nửa hợp lệ. Nếu chỉ muốn nhóm tham số, gọi đúng là **DTO/Parameter Object** và đừng hứa nó bảo vệ hành vi.

### 17.2. Không để DRY ép hai công việc khác nhau vào một đối tượng

Một phương thức tính **phí giao hàng** và một phương thức tính **phí hoàn hàng** có thể cùng dùng trọng lượng và vùng, nhưng chính sách/ngưỡng có thể do các nhóm khác nhau quyết định. Đừng tạo **UniversalShippingCalculation** với mười mode chỉ vì công thức hôm nay giống nhau. Chỉ chia sẻ các quy tắc đã được xác minh là chung.

## 18. Đo hiệu quả và giới hạn của chỉ số

| Bằng chứng | Có thể giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số field chỉ được dùng trong một method | Có ứng viên Temporary Field không? | Một số field là cache hoặc state hợp lệ |
| Số field phải reset/khởi tạo lại | Có phụ thuộc vào dọn dẹp state cũ không? | Reset có thể là một phần đúng của lifecycle |
| Số method phụ thuộc thứ tự gọi | API có trạng thái nửa khởi tạo khó dùng không? | Một state machine đúng có thể cần thứ tự |
| Số writer trên cùng instance | Rủi ro lẫn dữ liệu và concurrency đến đâu? | Phụ thuộc scope instance và môi trường chạy |
| Số test cần dựng cả service để test công thức | Logic tính có bị gắn quá chặt với hạ tầng không? | Integration test vẫn cần thiết cho toàn luồng |
| Lịch sử PR cùng sửa field/helper/reset | Một công việc có bị phân tán qua nhiều nơi? | PR có thể chứa nhiều lý do độc lập |
| Lỗi báo giá sai giữa các request | Có bằng chứng state leakage không? | Cần loại trừ version rate và chính sách giá thay đổi |
| Thời gian review và công sửa một quy tắc | Ranh giới mới có giúp tìm đúng nơi thay đổi? | Bị ảnh hưởng bởi người sửa và độ phức tạp yêu cầu |

Không có ngưỡng “hơn ba field tạm thì phải Extract Class”. Dùng chỉ số để **chọn nơi điều tra**, rồi kiểm chứng bằng hành vi, lý do thay đổi và khả năng đọc hiểu.

## 19. Bài tập tình huống và gợi ý lời giải

### Bài 1. Phân biệt Temporary Field và dữ liệu nghiệp vụ

**Invoice** có trường **paidAt?: Date** chỉ xuất hiện sau khi hóa đơn được thanh toán. **InvoicePrintService** có trường **currentPageNumber** và **currentPageTotal** chỉ được gán khi in một hóa đơn.

**Gợi ý:** **paidAt** có thể là trạng thái hợp lệ của vòng đời hóa đơn, cần được lưu và kiểm soát chuyển tiếp. Hai field **currentPage...** có thể là trạng thái tạm của **một lần in**, thích hợp làm biến cục bộ hoặc **InvoicePrintCalculation** riêng. Không dựa riêng vào việc field có thể rỗng.

### Bài 2. Ba bước tính phí qua helper

~~~ts
class FeeService {
  private weight = 0;
  private distance = 0;
  private total = 0;

  prepare(weight: number, distance: number): void {
    this.weight = weight;
    this.distance = distance;
  }

  compute(): void {
    this.total = this.weight * 2 + this.distance * 3;
  }

  result(): number {
    return this.total;
  }
}
~~~

**Câu hỏi:** Nên Extract Class hay chỉ viết một hàm?

**Gợi ý:** Với một công thức ngắn, **hàm thuần** nhận weight/distance, kiểm tra đầu vào rồi trả kết quả thường rõ hơn. Ba method công khai còn tạo temporal coupling: caller có thể gọi **result()** trước **compute()**. Chỉ cân nhắc Method Object khi công việc lớn hơn, có nhiều bước liên quan và cần đóng gói trạng thái trung gian.

### Bài 3. Service singleton tính giá

Một **QuoteService** singleton có **private currentCustomerId**, **private currentDiscount**, và gọi **await loyaltyApi.getTier()** giữa bước gán customer và tính discount. Hai request cùng lúc trả mức giảm sai khách hàng.

**Gợi ý:** Đây là **state leakage** giữa các invocation; chuyển dữ liệu tạm sang biến cục bộ hoặc object riêng từng request, không dùng các field singleton cho kết quả tạm. Thêm test đồng thời có kiểm soát. Kiểm tra cả việc provider trả dữ liệu cache đúng customer và cơ chế nhất quán nếu có lưu báo giá.

### Bài 4. Tạo một Context có 12 field optional

Nhóm đề nghị **CalculationContext** với 12 field đều optional và 8 method công khai có thể gọi tùy thứ tự để thay 12 field trên service.

**Gợi ý:** Việc di chuyển field không đủ nếu context vẫn có trạng thái nửa hợp lệ. Cần xác định các bước có ý nghĩa, ràng buộc đầu vào và API trả kết quả hoàn chỉnh; hoặc dùng hàm thuần với các giá trị cục bộ. Nếu có một state machine thực sự, hãy biểu diễn giai đoạn rõ thay vì cho caller gán mọi field.

### Bài 5. Dữ liệu đầu vào và kết quả có cần lưu không?

Ứng dụng tạo một báo giá giao hàng rồi người dùng có thể xác nhận trong vòng 30 phút. Bảng giá đổi trong thời gian chờ xác nhận.

**Gợi ý:** **ShippingQuoteCalculation** chỉ là công cụ tính tức thời; kết quả **Quote đã đưa cho người dùng** có thể cần được lưu cùng version, thời hạn hiệu lực và ID riêng theo nghiệp vụ. Không nên giữ instance Calculation Object trong bộ nhớ 30 phút để thay cho entity/snapshot đã chốt. Xác định rõ thời điểm giá có hiệu lực và chính sách tính lại nếu hết hạn.

### Bài 6. Kết quả test lỗi khi chạy song song

Hai request A/B dùng chung **MutableShippingQuoteService**. A ở vùng xa có bảo hiểm, B ở nội thành không bảo hiểm. Khi chạy riêng, cả hai đúng; chạy song song, A đôi khi nhận giá của B.

**Gợi ý:** Tìm các field như **currentZone**, **declaredValueCents** được gán trước await nhưng đọc sau await. Tạo test ép lịch để cả hai đã gán state rồi mới cho continuation chạy. Tách state theo invocation và kiểm thử **A, B độc lập**, không chỉ thêm reset.

### Bài 7. Một bộ tính tách ra nhưng trở thành Large Class

Sau khi tách, **UniversalCalculationObject** chứa logic báo giá giao, báo giá hoàn, thuế, hoa hồng, khuyến mãi và hàng chục field trạng thái.

**Gợi ý:** Ranh giới vẫn quá rộng vì chứa nhiều **lý do thay đổi**. Tìm những công việc có vòng đời và chính sách riêng; mỗi Calculation Object chỉ nên sở hữu một trách nhiệm, hoặc dùng các hàm thuần theo domain. Không gom chỉ vì các bước đều “là phép tính”.

## 20. Tổng kết

**Temporary Field là dấu hiệu sai lệch giữa vòng đời dữ liệu và vòng đời đối tượng giữ nó.** Nhiều field chỉ có ý nghĩa trong một lần xử lý không nên mặc nhiên sống trên service được tái sử dụng. Chúng có thể tạo trạng thái mặc định khó hiểu, temporal coupling, lỗi sau khi xử lý dở dang và nguy cơ lẫn dữ liệu khi các yêu cầu xen kẽ.

Khi nhiều field **cùng phục vụ một công việc**, hãy kiểm chứng ý nghĩa, các bước tính và thời gian tồn tại của chúng. Nếu quy trình có nhiều giá trị trung gian và các bước mang tên rõ ràng, **Extract Class / Method Object** ngắn hạn là một lựa chọn. Nếu phép tính ngắn, **biến cục bộ và hàm thuần** thường tốt hơn. Không nhầm field của vòng đời nghiệp vụ, cache có hợp đồng hay DTO với Temporary Field; cũng đừng tạo context mutable chỉ để chuyển smell sang class khác.

Refactoring nên được bảo vệ bằng test kết quả, điều kiện biên, lỗi sau await và nhiều invocation xen kẽ. **Thành công là state của mỗi công việc có chủ sở hữu và vòng đời rõ, bất biến được giữ, các lần gọi không ảnh hưởng lẫn nhau và chi phí bảo trì giảm**, chứ không phải tạo thêm thật nhiều class hoặc xóa mọi field có thể rỗng.
