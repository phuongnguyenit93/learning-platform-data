# Biểu diễn trạng thái và vòng đời rõ ràng để giảm kiểm tra giá trị rỗng

Một hệ thống checkout có đối tượng xử lý đơn hàng chứa các trường **currentQuote**, **holdId** và **confirmedOrderId**. Khi mới tạo đối tượng, cả ba đều rỗng. Sau khi tính giá, chỉ **currentQuote** có giá trị; sau khi giữ hàng, **holdId** mới xuất hiện; và sau khi xác nhận, **confirmedOrderId** được điền. Các phương thức liên tục hỏi: “Giá trị này đã có chưa?”, “Đang ở giai đoạn nào?”, “Có được gọi bước tiếp theo không?”. Một lời gọi sai thứ tự có thể dẫn đến ngoại lệ, dùng dữ liệu cũ hoặc âm thầm bỏ qua thao tác.

Đây là bối cảnh đáng nghi của **Temporary Field (trường tạm thời)**: một đối tượng mang những trường chỉ có nghĩa trong một số giai đoạn ngắn của quy trình, khiến phần lớn thời gian chúng không được sử dụng hoặc giữ giá trị rỗng. Tuy nhiên, **không phải mọi trường nullable đều là code smell**. Thời điểm giao hàng chưa có vì đơn chưa giao, một tên đệm tùy chọn, hoặc cache có quy tắc làm mới rõ ràng đều có thể là dữ liệu hợp lệ.

Bài học thuộc chương **Trường tạm thời** của module Code Smell, tập trung vào cách **biểu diễn trạng thái và vòng đời rõ ràng để giảm những kiểm tra null không cần thiết**. Ta sẽ tìm bằng chứng về các trường chỉ tồn tại theo pha, tách dữ liệu cục bộ khỏi trạng thái miền, mô hình hóa những trạng thái hợp lệ bằng TypeScript và kiểm thử chuyển tiếp. Mục tiêu không phải xóa hết câu lệnh kiểm tra rỗng, mà là **khi đã biết trạng thái, kiểu dữ liệu và API phải phản ánh được những gì chắc chắn tồn tại**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận biết Temporary Field thông qua **thời điểm trường được gán, được đọc, bị xóa và có ý nghĩa**.
2. Phân biệt trường tạm thời bất thường với **dữ liệu tùy chọn thực sự**, **cache**, **DTO** và **trạng thái miền có vòng đời**.
3. Xác định các **tổ hợp trạng thái không hợp lệ** do nhiều trường nullable độc lập tạo ra.
4. Chọn giữa **biến cục bộ**, **đối tượng ngữ cảnh cho một lần thực thi**, **discriminated union**, **state-specific types** hoặc **aggregate có hành vi**.
5. Kiểm thử các điều kiện trước–sau, thời điểm hết hạn, thứ tự thao tác, dữ liệu từ ranh giới và tác dụng phụ khi refactoring.
6. Hiểu vì sao mô hình kiểu rõ ràng giúp giảm null checks nhưng **không tự giải quyết tính đồng thời, persistence hoặc xác thực runtime**.

## 1. Temporary Field không đơn giản là “field có giá trị null”

Một trường được coi là *tạm thời* theo nghĩa của smell khi nó được cất trên một đối tượng có phạm vi sống rộng, nhưng **chỉ có ý nghĩa trong một phần rất ngắn của vòng đời hoặc một nhánh thuật toán**. Phần còn lại của chương trình phải ghi nhớ lúc nào trường được phép đọc.

Ví dụ:

~~~typescript
class ShippingPriceCalculator {
  private distanceBands?: number;
  private weightBands?: number;

  calculate(distanceKm: number, weightKg: number): number {
    this.distanceBands = Math.ceil(distanceKm);
    this.weightBands = Math.ceil(weightKg);

    return 20_000 +
      this.distanceBands * 2_500 +
      this.weightBands * 1_000;
  }
}
~~~

Hai giá trị **distanceBands** và **weightBands** chỉ tồn tại để tính một kết quả của một lời gọi. Nếu không có lý do giữ lại sau khi calculate hoàn tất, lưu chúng làm **trường của instance** làm vòng đời dài hơn cần thiết và khiến người bảo trì phải xem chúng có bị ghi đè ở lần gọi sau không.

Ở trường hợp này, biến cục bộ là đủ:

~~~typescript
function calculateShippingPriceVnd(
  distanceKm: number,
  weightKg: number
): number {
  const distanceBands = Math.ceil(distanceKm);
  const weightBands = Math.ceil(weightKg);

  return 20_000 + distanceBands * 2_500 + weightBands * 1_000;
}
~~~

Ví dụ chỉ minh họa **vị trí lưu trữ trạng thái**, chưa mô tả đầy đủ validation về quãng đường hoặc biểu phí. Với hệ thống thật, dữ liệu đầu vào và kết quả tiền cần được xác thực theo quy tắc nghiệp vụ.

**Điểm chính:** nếu dữ liệu chỉ phục vụ một lời gọi đồng bộ và không cần sống tiếp, **không có lý do tự động đưa nó thành field**. Nhưng nếu nhiều bước kéo dài theo thời gian cần duy trì một trạng thái đã được xác thực, chỉ dùng biến cục bộ có thể không đủ; lúc đó cần biểu diễn **vòng đời** cho đúng.

### 1.1. Dấu hiệu để bắt đầu điều tra

| Dấu hiệu | Câu hỏi chẩn đoán | Vì sao chưa đủ để kết luận? |
| --- | --- | --- |
| Nhiều trường khởi tạo null hoặc undefined. | Mỗi trường có ý nghĩa trong những pha nào? | Dữ liệu tùy chọn có thể là yêu cầu thật. |
| Hàm thường viết **if (!this.temp)** trước khi dùng. | Điều kiện này đang kiểm tra một **pha hợp lệ** hay chỉ che thiết kế không rõ? | Validation tại ranh giới vẫn cần thiết. |
| Trường được gán rồi xóa trong cùng một method. | Có thể chuyển thành biến cục bộ hoặc kết quả trả về không? | Có thể là bộ đệm quản lý tài nguyên được thiết kế chủ đích. |
| Một hàm phải đọc trường đã được method khác gán. | Thứ tự gọi có được thể hiện trong API/kiểu dữ liệu không? | Có thể là state machine hợp lệ nếu trạng thái được bảo vệ. |
| Nhiều trường nullable có quan hệ phụ thuộc. | Có thể biểu diễn các tổ hợp hợp lệ bằng từng biến thể không? | Dữ liệu từ DB có thể dùng nullable schema vì tương thích. |
| Đối tượng được tái sử dụng qua nhiều request. | Trường từ request cũ có thể rò vào request mới không? | Tái sử dụng object có cache được quản lý rõ có thể đúng thiết kế. |
| Test luôn phải gán trực tiếp field trước khi gọi method. | Có thiếu API chuyển tiếp có nghĩa không? | Test có thể đang cố truy cập private state thay vì kiểm tra hợp đồng. |

Đừng tạo quy tắc kiểu “hơn hai trường nullable là smell”. **Ý nghĩa theo vòng đời và rủi ro dùng sai** mới là bằng chứng.

## 2. Phân biệt bốn loại “giá trị chưa có”

Cùng là null hoặc undefined trong mã nguồn nhưng có thể thể hiện các ngữ nghĩa khác nhau.

### 2.1. Dữ liệu tùy chọn thực sự

Khách hàng có thể không có **middleName**, đơn hàng chưa giao chưa có **deliveredAt**, hoặc một sản phẩm có thể không có ảnh. Giá trị vắng mặt là **một kết quả nghiệp vụ hợp lệ**; không có yêu cầu bắt buộc tạo object khác chỉ để bỏ null.

Ví dụ:

~~~typescript
type CustomerProfile = Readonly<{
  customerId: string;
  middleName?: string;
}>;
~~~

Trường **middleName** tùy chọn không phụ thuộc việc đã gọi một method nào trước đó. Nếu không có dữ liệu, việc xử lý thiếu tên đệm là một phần của hợp đồng bình thường.

### 2.2. Trường chỉ có nghĩa trong một giai đoạn

**holdId** chỉ có nghĩa sau khi giữ hàng thành công. Nếu đối tượng có cả **status = "DRAFT"** lẫn **holdId**, đó là một tổ hợp trạng thái cần kiểm tra hoặc ngăn ngay từ mô hình.

### 2.3. Bộ nhớ đệm tính toán

**cachedTotal** có thể chưa được tính, hoặc cần tính lại khi dữ liệu nguồn thay đổi. Đây là một cơ chế cache; điều cần chẩn đoán là **quy tắc invalidation, quyền sở hữu, thời điểm hết hạn và tính đúng**, không phải chỉ vì giá trị ban đầu undefined.

### 2.4. Dữ liệu chưa được tải hoặc chưa biết

Một API có thể trả trường chưa được cung cấp, hoặc thông tin đang được tải bất đồng bộ. Nếu UI có các trạng thái **idle/loading/success/error**, một union theo trạng thái có thể diễn đạt tốt hơn **data? + error? + isLoading**. Nhưng ở ranh giới dữ liệu, việc phân biệt thiếu trường, null và giá trị sai kiểu vẫn cần validation.

| Ngữ nghĩa | Ví dụ | Lựa chọn thường phù hợp |
| --- | --- | --- |
| Tùy chọn hợp lệ | middleName, secondaryPhone | Optional field hoặc kiểu biểu diễn có chủ đích. |
| Chỉ xuất hiện sau chuyển tiếp | reservationId sau reserve | State-specific type hoặc state machine. |
| Tạm trong phép tính | distanceBands chỉ dùng trong calculate | Biến cục bộ hoặc kết quả trả về. |
| Cache có vòng đời | cachedExchangeRate | Cache có invalidation/expiry và chủ sở hữu. |
| Tải dữ liệu async | data hoặc error của request | Discriminated union về idle/loading/success/error. |
| Thiếu dữ liệu ở input ngoài | JSON không có required field | Parser/validator ở ranh giới, trả lỗi rõ. |

## 3. Ca thực hành: checkout với nhiều trường tạm thời

Giả sử luồng checkout có bốn giai đoạn nghiệp vụ:

1. **DRAFT:** đã có giỏ hàng nhưng chưa có báo giá hợp lệ.
2. **QUOTED:** đã tính báo giá, tổng tiền và hạn dùng.
3. **RESERVED:** đã giữ hàng thành công; có mã giữ chỗ.
4. **CONFIRMED:** tác vụ xác nhận đã được hệ thống ngoài và kho dữ liệu xử lý thành công; có mã đơn hàng.

Đây là quy trình giả định cho bài học, không phải quy trình bắt buộc của mọi sản phẩm. Các bước thanh toán, giữ hàng và xác nhận ở môi trường thực cần giao dịch, quyền truy cập, idempotency và cơ chế xử lý lỗi riêng.

### 3.1. Các trường có thời điểm tồn tại khác nhau

| Trường | DRAFT | QUOTED | RESERVED | CONFIRMED |
| --- | --- | --- | --- | --- |
| cartId và subtotalVnd | Có | Có | Có | Có thể chỉ cần cartId trong bản ghi đơn |
| shippingFeeVnd | Chưa có | Có | Có | Có thể lưu thành dữ liệu hóa đơn |
| quoteExpiresAtMs | Chưa có | Có | Có | Không còn ý nghĩa cho bước quyết định kế tiếp |
| holdId | Chưa có | Chưa có | Có | Có thể lưu trong audit, không cần để xác nhận tiếp |
| orderId | Chưa có | Chưa có | Chưa có | Có |

Nếu một object giữ **cả năm trường như những giá trị tùy chọn độc lập**, compiler không biết tổ hợp nào là hợp lệ. Điều đó tạo ra nhiều nhánh kiểm tra, ngay cả ở hàm chỉ được gọi sau khi giữ hàng.

### 3.2. Hiện trạng đáng nghi

~~~typescript
type Quote = Readonly<{
  shippingFeeVnd: number;
  totalVnd: number;
  expiresAtMs: number;
}>;

class CheckoutFlowLoose {
  cartId = "";
  subtotalVnd = 0;

  currentQuote?: Quote;
  holdId?: string;
  confirmedOrderId?: string;

  setCart(cartId: string, subtotalVnd: number): void {
    this.cartId = cartId;
    this.subtotalVnd = subtotalVnd;
    // Nếu đối tượng được dùng lại, các field khác có còn hợp lệ?
  }

  setQuote(quote: Quote): void {
    this.currentQuote = quote;
  }

  setReservation(holdId: string): void {
    this.holdId = holdId;
  }

  confirmationPayload(): {
    cartId: string;
    holdId: string;
    totalVnd: number;
  } {
    if (!this.currentQuote) {
      throw new Error("MISSING_QUOTE");
    }

    if (!this.holdId) {
      throw new Error("MISSING_RESERVATION");
    }

    return {
      cartId: this.cartId,
      holdId: this.holdId,
      totalVnd: this.currentQuote.totalVnd
    };
  }
}
~~~

Trong đoạn code trên:

- **setReservation** có thể được gọi trước **setQuote**; class không cấm.
- **setCart** có thể đổi giỏ hàng nhưng giữ báo giá và hold của giỏ trước, gây trạng thái cũ không khớp dữ liệu mới.
- Các hàm phía sau phải kiểm tra **currentQuote** và **holdId** mỗi lần sử dụng.
- Trạng thái **confirmedOrderId** có thể được gán trong bất kỳ thứ tự nào nếu mã thực tế thêm setter tương ứng.
- Nếu cùng instance được dùng qua nhiều lời gọi bất đồng bộ, các trường mutable có thể bị ghi đè bởi yêu cầu khác.

Việc giữ **undefined** ở những trường chưa có không phải bug tự thân. Smell nằm ở chỗ **API công khai không phản ánh thứ tự và các điều kiện bắt buộc**, làm quá nhiều trạng thái không hợp lệ trở nên có thể biểu diễn.

### 3.3. Vì sao chỉ thêm toán tử khẳng định không rỗng không chữa được?

~~~typescript
function unsafeTotal(flow: CheckoutFlowLoose): number {
  return flow.currentQuote!.totalVnd;
}
~~~

Dấu **!** trong TypeScript chỉ nói với compiler “hãy tin rằng giá trị tồn tại”. Nó **không tạo ra giá trị ở runtime**, không kiểm tra thứ tự thao tác và không làm báo giá cũ trở nên hợp lệ. Nếu method được gọi ở DRAFT, lỗi vẫn xảy ra.

**Không thay null checks bằng non-null assertions chỉ để giảm số dòng.** Cần làm cho sự tồn tại của dữ liệu trở thành **hệ quả của trạng thái hợp lệ**.

## 4. Từ các trường nullable độc lập sang những trạng thái có tên

Một cách đơn giản và rõ ràng trong TypeScript là dùng **discriminated union** (hợp kiểu có trường phân biệt) để mô tả các giai đoạn.

### 4.1. Mô hình theo giai đoạn

~~~typescript
type CartSnapshot = Readonly<{
  cartId: string;
  subtotalVnd: number;
}>;

type PriceQuote = Readonly<{
  shippingFeeVnd: number;
  totalVnd: number;
  expiresAtMs: number;
}>;

type DraftCheckout = Readonly<{
  kind: "DRAFT";
  cart: CartSnapshot;
}>;

type QuotedCheckout = Readonly<{
  kind: "QUOTED";
  cart: CartSnapshot;
  quote: PriceQuote;
}>;

type ReservedCheckout = Readonly<{
  kind: "RESERVED";
  cart: CartSnapshot;
  quote: PriceQuote;
  holdId: string;
}>;

type ConfirmedCheckout = Readonly<{
  kind: "CONFIRMED";
  cartId: string;
  orderId: string;
}>;

type CheckoutState =
  | DraftCheckout
  | QuotedCheckout
  | ReservedCheckout
  | ConfirmedCheckout;
~~~

Trong mô hình này:

- **DraftCheckout** không có field **quote** để caller vô tình đọc.
- **QuotedCheckout** luôn có **quote** theo hợp đồng kiểu tĩnh.
- **ReservedCheckout** luôn có **quote** và **holdId**.
- **ConfirmedCheckout** chứa dữ liệu có ý nghĩa sau khi xác nhận, thay vì giữ toàn bộ field tạm thời đến cuối vòng đời.

Trường **kind** là một mã phân biệt trạng thái có chủ đích, không phải một “magic string rải rác” nếu nó được dùng nhất quán trong các kiểu và hàm chuyển tiếp.

**Lưu ý về TypeScript:** kiểu dữ liệu trên vẫn là kiểu cấu trúc. Nếu caller ép kiểu, nhận JSON chưa được kiểm chứng hoặc tự tạo object hợp hình dạng nhưng nội dung sai, compiler không thể đảm bảo bất biến runtime. Phần tiếp theo dùng các factory có validation; với yêu cầu chặt hơn, có thể ẩn constructor/nhãn hiệu kiểu và kiểm soát các đường tạo dữ liệu.

### 4.2. Hàm chỉ nhận trạng thái cần thiết

~~~typescript
function reservationSummary(
  state: ReservedCheckout
): string {
  return state.holdId + ":" + state.quote.totalVnd;
}
~~~

Hàm này **không cần kiểm tra holdId hay quote có tồn tại không**, vì kiểu tham số đã giới hạn đầu vào là **ReservedCheckout**. Điều kiện “chỉ được gọi ở giai đoạn RESERVED” giờ xuất hiện ngay trong **chữ ký**.

~~~typescript
function totalForCheckoutScreen(
  state: CheckoutState
): number | null {
  switch (state.kind) {
    case "DRAFT":
      return null;
    case "QUOTED":
    case "RESERVED":
      return state.quote.totalVnd;
    case "CONFIRMED":
      // Số tiền cuối cùng, nếu cần, lấy từ bản ghi đơn.
      return null;
  }
}
~~~

Ở đây **null vẫn có nghĩa hợp lệ**: màn hình không có tổng báo giá để hiển thị ở hai pha được thiết kế như vậy. Mục tiêu không phải loại bỏ mọi null khỏi giao diện, mà là **không bắt mọi hàm đoán dữ liệu nào tồn tại**.

### 4.3. Kiểm tra bao phủ các trạng thái khi hệ thống tiến hóa

~~~typescript
function assertNever(value: never): never {
  throw new Error("Unexpected checkout state: " + String(value));
}

function checkoutLabel(state: CheckoutState): string {
  switch (state.kind) {
    case "DRAFT":
      return "Chưa báo giá";
    case "QUOTED":
      return "Đã báo giá";
    case "RESERVED":
      return "Đã giữ hàng";
    case "CONFIRMED":
      return "Đã xác nhận";
    default:
      return assertNever(state);
  }
}
~~~

Nếu thêm giai đoạn **CANCELLED** vào **CheckoutState** nhưng quên cập nhật switch, TypeScript có thể báo lỗi ở **assertNever** khi quy trình typecheck được chạy nghiêm túc. Không nên dùng **default: return ""** để che một trạng thái mới chưa được xử lý.

## 5. Tạo trạng thái hợp lệ bằng factory và phép chuyển tiếp

Một union chỉ nêu hình dạng. Để nó thực sự giúp kiểm soát vòng đời, cần xác định **cách hợp lệ để đi từ trạng thái này sang trạng thái khác** và những điều kiện được bảo vệ.

Trong ví dụ này:

- **subtotalVnd** và **shippingFeeVnd** là số nguyên an toàn không âm.
- **totalVnd = subtotalVnd + shippingFeeVnd** và vẫn nằm trong miền số nguyên an toàn.
- **expiresAtMs** là timestamp nguyên an toàn, lớn hơn thời gian báo giá **nowMs**.
- Khi giữ hàng, **nowMs < expiresAtMs**.
- **holdId**, **cartId** và **orderId** phải là chuỗi không trắng.
- Mỗi bước trả một giá trị trạng thái mới và không sửa trạng thái đầu vào.

Các quy tắc này chỉ là **đặc tả minh họa**. Nếu hệ thống có giảm giá, thuế, nhiều loại tiền tệ hoặc chi phí khác, cần thay công thức và bất biến theo yêu cầu được xác nhận, không ép dụng ví dụ.

### 5.1. Tạo DRAFT

~~~typescript
function requireNonBlank(value: string, field: string): void {
  if (typeof value !== "string" || value.trim() === "") {
    throw new Error("INVALID_" + field);
  }
}

function createDraft(
  cartId: string,
  subtotalVnd: number
): DraftCheckout {
  requireNonBlank(cartId, "CART_ID");

  if (!Number.isSafeInteger(subtotalVnd) ||
      subtotalVnd < 0) {
    throw new RangeError("INVALID_SUBTOTAL_VND");
  }

  const cart = Object.freeze({
    cartId,
    subtotalVnd
  });

  return Object.freeze({
    kind: "DRAFT" as const,
    cart
  });
}
~~~

**createDraft** đặt điều kiện đầu vào của CartSnapshot ở một nơi. Nó cũng sao chép các giá trị nguyên thủy thành object riêng và dùng **Object.freeze** để giữ snapshot trong ví dụ không đổi tại runtime.

Nếu nhận dữ liệu trực tiếp từ JSON/HTTP với kiểu **unknown**, cần một parser xác nhận cấu trúc trước khi truyền vào hàm, thay vì chỉ ép kiểu **as DraftCheckout**.

### 5.2. Chuyển từ DRAFT sang QUOTED

~~~typescript
function attachQuote(
  draft: DraftCheckout,
  shippingFeeVnd: number,
  expiresAtMs: number,
  nowMs: number
): QuotedCheckout {
  if (!Number.isSafeInteger(shippingFeeVnd) ||
      shippingFeeVnd < 0) {
    throw new RangeError("INVALID_SHIPPING_FEE_VND");
  }

  if (!Number.isSafeInteger(nowMs) ||
      !Number.isSafeInteger(expiresAtMs) ||
      expiresAtMs <= nowMs) {
    throw new RangeError("INVALID_QUOTE_EXPIRY");
  }

  const totalVnd =
    draft.cart.subtotalVnd + shippingFeeVnd;

  if (!Number.isSafeInteger(totalVnd)) {
    throw new RangeError("TOTAL_VND_OVERFLOW");
  }

  const quote = Object.freeze({
    shippingFeeVnd,
    totalVnd,
    expiresAtMs
  });

  return Object.freeze({
    kind: "QUOTED" as const,
    cart: draft.cart,
    quote
  });
}
~~~

**attachQuote** chỉ nhận **DraftCheckout**. Không thể vô tình gọi qua một **ReservedCheckout** trong TypeScript đã được kiểm tra kiểu mà không gặp cảnh báo tương ứng. Hành vi được tách khỏi một instance có ba field nullable và chuyển thành **một phép biến đổi có điều kiện rõ**.

Tham số **nowMs** được truyền vào để việc xác nhận thời hạn có thể kiểm thử một cách xác định. Trong application service thật, nguồn đồng hồ có thể được tiêm từ bên ngoài, nhưng không nên để hàm thuần tự đọc **Date.now()** nếu mục tiêu là tái hiện kết quả chính xác theo dữ liệu.

### 5.3. Chuyển từ QUOTED sang RESERVED

~~~typescript
function attachReservation(
  quoted: QuotedCheckout,
  holdId: string,
  nowMs: number
): ReservedCheckout {
  requireNonBlank(holdId, "HOLD_ID");

  if (!Number.isSafeInteger(nowMs) ||
      nowMs >= quoted.quote.expiresAtMs) {
    throw new Error("QUOTE_EXPIRED");
  }

  return Object.freeze({
    kind: "RESERVED" as const,
    cart: quoted.cart,
    quote: quoted.quote,
    holdId
  });
}
~~~

Hàm này **chỉ mô hình hóa kết quả đã giữ hàng thành công**. Nó **không gọi kho dữ liệu và không thật sự đặt chỗ**. Trong thực tế, application service phải gọi hệ thống tồn kho, nhận kết quả giữ chỗ được xác thực, rồi mới tạo **ReservedCheckout**.

Có một khoảng thời gian giữa kiểm tra quote và giữ hàng thật. Kiểm tra hạn bằng **nowMs** trong bộ nhớ không tự bảo đảm kho còn hàng hoặc reservation vẫn hợp lệ. Ranh giới cập nhật bền vững vẫn cần cơ chế nhất quán.

### 5.4. Chuyển từ RESERVED sang CONFIRMED

~~~typescript
function recordConfirmation(
  reserved: ReservedCheckout,
  orderId: string
): ConfirmedCheckout {
  requireNonBlank(orderId, "ORDER_ID");

  return Object.freeze({
    kind: "CONFIRMED" as const,
    cartId: reserved.cart.cartId,
    orderId
  });
}
~~~

Tên **recordConfirmation** ở đây có nghĩa là **biểu diễn một sự kiện đã được xác nhận bởi hệ thống có thẩm quyền**. Nó không thanh toán tiền, không phát thông báo và không thay thế một transaction.

Nếu hệ thống nghiệp vụ cần lưu phí cuối cùng, mã giữ chỗ hoặc dấu thời gian trong đơn hàng đã xác nhận, **ConfirmedCheckout** phải mang những dữ liệu cần thiết theo hợp đồng. Ví dụ cố ý không giữ các trường chỉ còn phục vụ quá trình tính báo giá nhằm minh họa việc **không giữ trường tạm sau khi đã hết ý nghĩa**.

### 5.5. Dùng thử chuỗi chuyển tiếp hợp lệ

~~~typescript
const draft = createDraft("CART-101", 100_000);

const quoted = attachQuote(
  draft,
  12_000,
  2_000,
  1_000
);

const reserved = attachReservation(
  quoted,
  "HOLD-123",
  1_500
);

const confirmed = recordConfirmation(
  reserved,
  "ORDER-456"
);

console.log(draft.kind);             // DRAFT
console.log(quoted.quote.totalVnd);  // 112000
console.log(reserved.holdId);        // HOLD-123
console.log(confirmed.orderId);      // ORDER-456
~~~

Những mốc thời gian 1.000, 1.500 và 2.000 là **giá trị giả định cho test**, không phải timestamp sử dụng để đặt hàng thật. Các snapshot trước đó vẫn giữ nguyên. Mỗi biến trong đoạn mã có một **kiểu giai đoạn rõ**, nên hàm phù hợp không cần liên tục hỏi field có rỗng hay không.

## 6. Loại bỏ những trạng thái không có nghĩa

Mô hình cũ có ba trường **currentQuote?**, **holdId?** và **confirmedOrderId?** độc lập. Về mặt tổ hợp tồn tại/vắng mặt, ba cờ nhị phân tạo tới **2³ = 8** tổ hợp trước cả khi xét nội dung. Nhiều tổ hợp trong số đó không hợp lệ: đã có hold nhưng chưa quote, đã confirmed nhưng không biết order, đổi cart nhưng quote còn giữ của cart cũ.

Discriminated union làm cho những tổ hợp ấy không thuộc các biến thể kiểu đã định nghĩa:

~~~typescript
type InvalidLooseState = {
  kind: "DRAFT";
  holdId: "HOLD-123"; // Có mã giữ chỗ ở DRAFT là vô nghĩa.
};
~~~

Đây là **một ví dụ về trạng thái vô nghĩa**, không phải một biến thể hợp lệ của **CheckoutState**. Trong code TypeScript được typecheck, object literal có trường **kind: "DRAFT"** và **holdId** không khớp với mô hình DraftCheckout dự kiến khi gán trực tiếp.

**Cẩn trọng:** TypeScript sử dụng structural typing và kiểm tra excess property theo ngữ cảnh. Một object từ biến trung gian, dữ liệu JSON, ép kiểu hoặc mã JavaScript vẫn có thể mang trường thừa. Union giúp mô tả **hình dạng và lối sử dụng đúng ở thời điểm biên dịch**, không ngăn mọi cách làm dữ liệu sai ở runtime.

### 6.1. Khi nào thật sự giảm được null checks?

Giảm được khi một hàm yêu cầu **đúng trạng thái** và compiler suy ra những field bắt buộc đã có:

~~~typescript
function canProceedToConfirmation(
  state: ReservedCheckout
): boolean {
  return state.holdId.length > 0 &&
    state.quote.totalVnd >= 0;
}
~~~

Với các hàm **chỉ nhận CheckoutState nói chung**, cần kiểm tra **kind** để chọn hành vi tương ứng. Đó là **kiểm tra trạng thái hợp lệ**, không phải sự lặp lại của nhiều null checks rời rạc.

Một nơi kiểm tra trạng thái tập trung rồi gọi hàm theo từng pha sẽ dễ đọc hơn việc mọi hàm kiểm tra **quote**, **holdId**, **orderId** độc lập.

## 7. Phân biệt “giai đoạn” với “trạng thái kỹ thuật của lời gọi”

Một quy trình có thể có hai vòng đời khác nhau:

- **Trạng thái nghiệp vụ**: đơn ở DRAFT, được giữ hàng, xác nhận, hủy.
- **Trạng thái thực thi kỹ thuật**: API đang tải, tính phí đang chạy, retry lần 2, request bị timeout.

Không nên đặt tất cả vào một object với nhiều cờ độc lập như **isLoading**, **hasQuote**, **isReserved**, **retryCount**, **lastError** mà không có mô hình rõ.

### 7.1. Các pha bất đồng bộ của UI

Một dữ liệu remote có thể được diễn đạt như sau:

~~~typescript
type RemoteResult<T> =
  | { kind: "IDLE" }
  | { kind: "LOADING" }
  | { kind: "SUCCESS"; data: T }
  | { kind: "ERROR"; message: string };

function describeRemoteQuote(
  result: RemoteResult<PriceQuote>
): string {
  switch (result.kind) {
    case "IDLE":
      return "Chưa yêu cầu báo giá";
    case "LOADING":
      return "Đang tải báo giá";
    case "SUCCESS":
      return "Tổng: " + result.data.totalVnd;
    case "ERROR":
      return "Lỗi: " + result.message;
  }
}
~~~

Một **RemoteResult** như vậy ngăn các trạng thái không mong muốn, chẳng hạn **isLoading = true** nhưng đồng thời **error** lại được dùng như kết quả cuối. Tuy nhiên, một giao diện có thể hợp lệ khi **đang tải lại** nhưng vẫn hiển thị **dữ liệu cũ**. Khi đó cần mở rộng mô hình để phản ánh hành vi stale-while-revalidate, thay vì tuyên bố mọi dữ liệu phải vắng mặt trong LOADING.

### 7.2. Đừng lẫn trạng thái UI với vòng đời của đơn hàng

Một request **ERROR** có thể thất bại ở tầng giao diện, nhưng đơn hàng thật tại server đã được xác nhận. **RemoteResult.ERROR** không tương đương **CheckoutState.CANCELLED**. Cần tìm nguồn sự thật và cơ chế truy vấn lại để tránh tạo trạng thái miền sai từ một lỗi mạng.

## 8. Khi nào chuyển field tạm thành biến cục bộ là đủ?

Không phải mọi trường tạm đều biểu diễn giai đoạn nghiệp vụ. Nếu một phép tính chỉ cần dữ liệu trong thời gian chạy một lời gọi, **Replace Temporary Field with Local Variable** hoặc **Extract Function** thường đơn giản hơn state machine.

### 8.1. Trường chỉ phục vụ một công thức

~~~typescript
class DiscountCalculatorBefore {
  private grossVnd?: number;
  private discountVnd?: number;

  totalAfterDiscount(
    unitPriceVnd: number,
    quantity: number
  ): number {
    this.grossVnd = unitPriceVnd * quantity;
    this.discountVnd = Math.floor(this.grossVnd * 0.1);

    return this.grossVnd - this.discountVnd;
  }
}
~~~

Trong ví dụ, **grossVnd** và **discountVnd** không cần tồn tại sau khi hàm trả kết quả. Có thể chuyển thành biến cục bộ:

~~~typescript
function totalAfterDiscountVnd(
  unitPriceVnd: number,
  quantity: number
): number {
  const grossVnd = unitPriceVnd * quantity;
  const discountVnd = Math.floor(grossVnd * 0.1);

  return grossVnd - discountVnd;
}
~~~

Hai bản minh họa **cùng công thức**, chưa bao gồm validation miền tiền và số lượng. Với hệ thống thật, cần bảo vệ đầu vào, đơn vị, overflow, cách làm tròn và thời điểm áp dụng chính sách.

**Lợi ích chính:** hàm có các biến chỉ sống trong lời gọi; không có tình trạng một lần tính toán đọc nhầm kết quả tạm của lần trước. Không cần tạo **PriceCalculationState** có bốn lớp và nhiều giai đoạn chỉ để thay thế hai biến cục bộ.

### 8.2. Khi nhiều hàm nhỏ trong một thuật toán dùng chung dữ liệu tạm

Một số chương trình dùng field để chia sẻ **trạng thái của một lần xử lý** giữa nhiều method private. Thay vì đưa chúng thành field của service dùng lâu, có thể dùng **parameter object** dành cho một lần thực thi:

~~~typescript
type CalculationContext = Readonly<{
  grossVnd: number;
  shippingFeeVnd: number;
}>;

function calculateTaxVnd(
  context: CalculationContext
): number {
  return Math.floor(
    (context.grossVnd + context.shippingFeeVnd) * 0.08
  );
}

function calculateGrandTotalVnd(
  context: CalculationContext
): number {
  return context.grossVnd +
    context.shippingFeeVnd +
    calculateTaxVnd(context);
}
~~~

**CalculationContext** có vòng đời rõ: tồn tại trong một lần tính toán và được truyền tường minh, không bị cất trong singleton hoặc service tái sử dụng. Dữ liệu của ví dụ cần được tạo bằng một parser/factory phù hợp nếu có rủi ro không hợp lệ hoặc overflow.

Đừng chuyển toàn bộ những trường tạm thành một **EverythingContext** khổng lồ chứa cả database, HTTP request, logger, transaction và dữ liệu miền. Hãy giữ context nhỏ, đúng trách nhiệm và chỉ dùng trong phạm vi có ý nghĩa.

## 9. Khi nào cần Extract Class hoặc state object?

Nếu một luồng gồm nhiều bước hợp lệ, các bước này có thể chạy ở những thời điểm khác nhau và cần bảo vệ bất biến giữa chúng, **tạo một đối tượng đại diện trạng thái** có thể hợp lý hơn biến cục bộ.

Các lựa chọn thường gặp:

| Tình huống đã xác nhận | Lựa chọn | Điều cần cân nhắc |
| --- | --- | --- |
| Trường chỉ dùng trong một hàm đồng bộ. | Biến cục bộ. | Tránh tạo thêm object không có ích. |
| Một bộ dữ liệu tạm được truyền giữa vài hàm trong cùng operation. | Parameter object/context theo lần gọi. | Không giữ context lâu hơn operation. |
| Trạng thái có các pha khác nhau với dữ liệu bắt buộc khác nhau. | Discriminated union và hàm chuyển tiếp. | Parser runtime, test transition và API theo pha. |
| Đối tượng có identity, vòng đời và bất biến quan trọng. | Aggregate/state object có hành vi kiểm soát. | Persistence, cập nhật đồng thời, transaction. |
| Quy tắc theo pha được thực hiện bởi nhiều loại đối tượng phức tạp. | State pattern/polymorphism khi có bằng chứng. | Nhiều class có thể là quá mức với vài pha đơn giản. |
| Giá trị vắng mặt là tùy chọn hợp lệ. | Optional hoặc nullable field có tài liệu rõ. | Không xóa tính tùy chọn chỉ vì muốn tránh null. |
| Cache có invalidation, TTL và ownership. | Cache có trách nhiệm riêng. | Kiểm tra stale data, thread/process safety. |

Một **Extract Class** hữu ích khi di chuyển cụm field tạm và hành vi thực sự cùng thuộc **một khái niệm**. Nhưng nếu chỉ gom **lastPrice**, **lastError**, **retryCount**, **dbConnection** vào **RequestContext** mà không làm rõ vòng đời, vấn đề có thể chỉ chuyển vị trí.

### 9.1. Vấn đề của class với nhiều field nullable không được giải quyết bằng setter

~~~typescript
class CheckoutContextWithSetters {
  quote: PriceQuote | null = null;
  holdId: string | null = null;

  setQuote(quote: PriceQuote): void {
    this.quote = quote;
  }

  setHoldId(holdId: string): void {
    this.holdId = holdId;
  }
}
~~~

Đoạn code này làm cho việc ghi field đi qua phương thức nhưng **vẫn cho phép setHoldId trước setQuote**. **Encapsulate Field** chỉ có lợi khi API mới **thực thi bất biến hoặc quy tắc chuyển trạng thái**, không phải chỉ thay cú pháp gán.

## 10. Xác minh vòng đời bằng test, không chỉ bằng nhìn kiểu dữ liệu

### 10.1. Ma trận test chuyển tiếp

| Dữ liệu/pha | Hành động | Mong đợi | Rủi ro được bảo vệ |
| --- | --- | --- | --- |
| DRAFT hợp lệ | attachQuote với phí và hạn hợp lệ | QUOTED có quote; DRAFT cũ không đổi | Báo giá có chủ sở hữu theo pha |
| DRAFT | attachQuote với phí âm | Từ chối INVALID_SHIPPING_FEE_VND | Bất biến tiền |
| DRAFT | attachQuote với hạn đã hết | Từ chối INVALID_QUOTE_EXPIRY | Không phát hành quote hết hạn |
| QUOTED còn hạn | attachReservation với holdId hợp lệ | RESERVED có quote và holdId | Chuyển tiếp theo đúng điều kiện |
| QUOTED hết hạn | attachReservation | Từ chối QUOTE_EXPIRED | Không dùng báo giá cũ |
| QUOTED | attachReservation với holdId rỗng | Từ chối INVALID_HOLD_ID | Không tạo trạng thái giữ hàng vô danh |
| RESERVED | recordConfirmation với orderId hợp lệ | CONFIRMED có orderId | Thể hiện kết quả xác nhận |
| RESERVED | recordConfirmation với orderId rỗng | Từ chối INVALID_ORDER_ID | Không tạo đơn thiếu định danh |
| DRAFT | Gọi hàm chỉ nhận RESERVED | Không đúng hợp đồng kiểu tĩnh | Không cho xử lý sai giai đoạn trong code đã typecheck |
| Bất kỳ pha | Nhận JSON không hợp lệ | Bị parser từ chối ở ranh giới | Không tin dữ liệu từ ngoài |

Bảng này được xây theo **hợp đồng giả định trong bài**. Trong sản phẩm thật, phải bổ sung **cancel**, **expire**, **retry**, **release reservation** và cách xử lý trường hợp nửa chừng nếu chúng nằm trong phạm vi nghiệp vụ.

### 10.2. Test hành vi và bất biến sau chuyển tiếp

~~~typescript
describe("checkout state transitions", () => {
  it("moves from draft to quoted to reserved", () => {
    const draft = createDraft("C-1", 100_000);

    const quoted = attachQuote(
      draft,
      12_000,
      2_000,
      1_000
    );

    const reserved = attachReservation(
      quoted,
      "H-1",
      1_500
    );

    expect(draft.kind).toBe("DRAFT");
    expect(quoted.kind).toBe("QUOTED");
    expect(quoted.quote.totalVnd).toBe(112_000);
    expect(reserved.kind).toBe("RESERVED");
    expect(reserved.holdId).toBe("H-1");

    // Trạng thái ở pha trước vẫn là snapshot độc lập.
    expect(draft).not.toHaveProperty("quote");
    expect(quoted).not.toHaveProperty("holdId");
  });

  it("rejects expired quotations", () => {
    const draft = createDraft("C-2", 100_000);
    const quoted = attachQuote(
      draft,
      12_000,
      2_000,
      1_000
    );

    expect(() =>
      attachReservation(quoted, "H-2", 2_000)
    ).toThrow("QUOTE_EXPIRED");
  });
});
~~~

Đây là cú pháp minh họa kiểu Jest/Vitest. Các hàm được giả định cùng phạm vi hoặc import đúng; những timestamp nhỏ là giá trị điều khiển test.

### 10.3. Test trường hợp biên của quote

~~~typescript
it("rejects invalid quote money and expiry", () => {
  const draft = createDraft("C-3", 100_000);

  expect(() =>
    attachQuote(draft, -1, 2_000, 1_000)
  ).toThrow("INVALID_SHIPPING_FEE_VND");

  expect(() =>
    attachQuote(draft, 0, 1_000, 1_000)
  ).toThrow("INVALID_QUOTE_EXPIRY");
});

it("does not allow a blank confirmation identifier", () => {
  const draft = createDraft("C-4", 5_000);
  const quoted = attachQuote(draft, 0, 2_000, 1_000);
  const reserved = attachReservation(
    quoted,
    "H-4",
    1_500
  );

  expect(() =>
    recordConfirmation(reserved, " ")
  ).toThrow("INVALID_ORDER_ID");
});
~~~

Test cần bao gồm **đầu vào rỗng**, **giá trị biên**, **giá trị hết hạn**, **trường không còn tồn tại sau chuyển pha** và **dữ liệu không hợp lệ từ ranh giới**. Nếu kiểm thử chỉ có đường thành công, việc thêm union có thể làm mã đẹp hơn mà không bảo vệ sai lệch nghiệp vụ.

### 10.4. Kiểm tra kiểu trong quá trình build

Một lợi ích quan trọng của union là những thao tác sai giai đoạn có thể bị typecheck phát hiện.

~~~typescript
const aDraft = createDraft("C-5", 5_000);

// Trong code được typecheck, hàm sau không nhận DraftCheckout.
// recordConfirmation(aDraft, "O-5");

// Phải có ReservedCheckout sau chuyển tiếp hợp lệ.
~~~

Các test runtime không thể thay thế **TypeScript typecheck**. Ngược lại, typecheck không thay thế test runtime với HTTP, JSON, local storage hay dữ liệu deserialize.

Nếu cần test compile-time, có thể sử dụng cơ chế **@ts-expect-error** trong bộ test kiểu riêng của dự án; nhưng bài này không tự thêm build script hoặc thay cấu hình compiler.

## 11. Tổ chức luồng điều phối và side effect

Các hàm tạo trạng thái ở trên **không nên được hiểu là toàn bộ checkout**. Một application service thật phải điều phối hệ thống báo giá, giữ hàng, thanh toán và lưu đơn.

~~~mermaid
flowchart TD
  A["DRAFT: cart hợp lệ"] --> B["Lấy báo giá từ pricing policy"]
  B --> C["QUOTED: quote + hạn dùng"]
  C --> D["Yêu cầu giữ hàng tại inventory service"]
  D --> E["RESERVED: holdId"]
  E --> F["Thanh toán/lưu đơn theo hợp đồng"]
  F --> G["CONFIRMED: orderId"]
  D -->|Lỗi hoặc hết hạn| R["Báo lỗi / yêu cầu báo giá lại"]
  F -->|Lỗi| S["Retry hoặc bù trừ theo chính sách"]
~~~

Sơ đồ cho thấy **trạng thái miền** và **tác dụng phụ** liên quan nhưng không đồng nhất. Tạo một object **ReservedCheckout** không thực hiện hành vi giữ hàng; chỉ hệ thống tồn kho có thẩm quyền mới xác nhận reservation thật.

### 11.1. Tách “đang xử lý” khỏi “đã hoàn thành”

Một sai lầm thường gặp là đặt **holdId** vào state ngay khi *bắt đầu* gọi API giữ hàng. Nếu request thất bại, trạng thái có thể trông như đã giữ thành công. Chỉ chuyển sang **RESERVED** sau khi nhận và kiểm chứng kết quả từ hệ thống có thẩm quyền.

Nếu cần mô tả **đang chờ giữ hàng**, có thể thêm **RESERVING** hoặc một lớp trạng thái async riêng. Không nên ép một trạng thái “đã hoàn thành” đại diện cho tác vụ chưa hoàn thành.

### 11.2. Xử lý lỗi ở giữa các bước

Giả sử giữ hàng thành công nhưng thanh toán lỗi. Không thể chỉ chuyển một biến **kind = "DRAFT"** rồi coi số lượng hàng đã được giải phóng. Cần nghiệp vụ **release reservation**, retry, timeout hoặc bù trừ theo hợp đồng. Một union giúp phân biệt trạng thái, nhưng **không tự thực thi giao dịch hoặc khôi phục side effect**.

### 11.3. Thời hạn và đồng hồ thực tế

Hàm attachReservation kiểm tra **nowMs < expiresAtMs** theo giá trị được đưa vào. Trong hệ thống phân tán, đồng hồ có thể lệch, dữ liệu quote có thể đã bị thu hồi hoặc tồn kho thay đổi. Hệ thống nắm quyền giữ chỗ vẫn phải xác nhận điều kiện của mình tại thời điểm thực hiện.

**Không coi kiểm tra hạn ở client hoặc domain model là bảo đảm thanh toán/giữ hàng thành công.**

## 12. Kiểu trạng thái không tự giải quyết cập nhật đồng thời

Hai request có thể cùng đọc CheckoutState **QUOTED**, rồi cùng cố giữ hàng. Nếu cả hai tạo một **ReservedCheckout** khác nhau trong bộ nhớ và ghi đè không có kiểm tra phiên bản, hệ thống vẫn có thể sinh hai hold hoặc làm mất trạng thái.

### 12.1. Kiểm soát chuyển trạng thái ở persistence

Một ví dụ ý tưởng là cập nhật có điều kiện:

~~~sql
UPDATE checkout_sessions
SET state = 'RESERVED',
    hold_id = :holdId,
    version = version + 1
WHERE session_id = :sessionId
  AND state = 'QUOTED'
  AND version = :expectedVersion;
~~~

Ứng dụng phải kiểm tra số dòng cập nhật, xử lý trường hợp mất quyền chuyển tiếp, bảo vệ tính duy nhất của hold và đồng bộ với hệ thống giữ hàng thực tế. Nếu reservation đã thành công ở hệ thống ngoài nhưng cập nhật DB thất bại, cần phương án retry/idempotency hoặc bù trừ phù hợp.

SQL trên chỉ mô tả một bước điều kiện, **không phải toàn bộ giao dịch đặt hàng**. Cách xử lý đúng phụ thuộc DB, isolation, message delivery và quy tắc nghiệp vụ.

### 12.2. Không lẫn ràng buộc TypeScript với an toàn bảo mật

Một client có thể gửi JSON chứa **kind: "CONFIRMED"** và **orderId** giả. Không được tin chỉ vì JSON phù hợp hình dạng ConfirmedCheckout. Việc xác nhận đã thành công phải dựa vào **hệ thống có thẩm quyền**, quyền truy cập, dữ liệu đã lưu và kết quả giao dịch.

Kiểu dữ liệu giúp người lập trình **dùng API đúng**, không thay thế xác thực đầu vào, phân quyền hoặc nguồn sự thật.

## 13. Chọn cách tổ chức khi phải lưu trạng thái vào database

Một database quan hệ thường lưu các cột nullable vì một bảng chứa dữ liệu thuộc nhiều giai đoạn. Chẳng hạn có các cột:

~~~text
checkout_sessions
  id
  state
  cart_id
  subtotal_vnd
  shipping_fee_vnd       NULL ở DRAFT
  quote_expires_at_ms    NULL ở DRAFT
  hold_id                NULL trước RESERVED
  order_id               NULL trước CONFIRMED
  version
~~~

Một số nullable column là **hợp lý ở storage schema**. Điều đáng cải thiện là **không mang object hàng chục field nullable ấy xuyên toàn domain** và buộc mọi hàm tự kiểm tra từng field.

### 13.1. Mapper theo trạng thái

Tại ranh giới repository:

1. Đọc **state** và các cột.
2. Xác thực các field bắt buộc của trạng thái đó có mặt và hợp lệ.
3. Chuyển thành **DraftCheckout**, **QuotedCheckout**, **ReservedCheckout** hoặc **ConfirmedCheckout**.
4. Nếu row vi phạm hợp đồng, trả lỗi dữ liệu có thể quan sát và xử lý, **không tự điền giá trị mặc định để che lỗi**.

Ví dụ, row **state = RESERVED** nhưng **hold_id = NULL** là dữ liệu không nhất quán theo quy tắc bài. Mapper không nên tạo **ReservedCheckout** với holdId giả.

### 13.2. Những trường hợp không cần chuyển toàn bộ schema

Nếu đây là hệ thống kế thừa có nhiều consumer trực tiếp đọc bảng, đổi schema có thể gây breaking change lớn. Có thể **giữ schema tương thích** nhưng chuyển validation và mapping về một lớp ranh giới, giúp domain làm việc với trạng thái rõ ràng.

Ngược lại, nếu dữ liệu được lưu thành event hoặc từng bảng theo pha, mô hình vật lý có thể khác. Đừng lựa chọn database schema chỉ vì trong TypeScript dùng discriminated union.

## 14. Các trạng thái hợp lệ và trường hợp không nên loại bỏ null

Một yêu cầu cực đoan “không có null ở bất kỳ đâu” dễ dẫn tới giá trị giả hoặc class không cần thiết.

### 14.1. Tính tùy chọn là sự thật nghiệp vụ

**deliveredAt = null** ở đơn chưa giao có thể là hợp đồng hợp lý; muốn có phương thức **isDelivered()** hoặc một union theo trạng thái còn phụ thuộc rủi ro và trách nhiệm. Không phải cứ dữ liệu tùy chọn là Temporary Field.

### 14.2. Dữ liệu chưa biết khác dữ liệu không áp dụng

Một trường **taxId** vắng mặt vì khách hàng **không cần** cung cấp có ý nghĩa khác với **chưa tải taxId** do API lỗi. Nếu muốn chính xác, mô hình có thể phải phân biệt **NOT_APPLICABLE**, **UNKNOWN**, **AVAILABLE** thay vì gộp tất cả vào null.

### 14.3. Null Object có thể che một trạng thái sai

Thay **currentQuote = null** bằng **Quote.zero()** và luôn tính tiền bằng 0 có thể nguy hiểm: giỏ chưa báo giá không đồng nghĩa báo giá thực tế bằng 0. **Null Object/Special Case** chỉ hợp lý khi đối tượng mặc định có ngữ nghĩa được xác nhận, không phải cách che việc chưa hoàn thành một pha.

### 14.4. Dữ liệu không phải lúc nào cũng nên lưu thành class

Một pipeline theo hàm có thể có các kết quả **Result<T, E>**, các kiểu trạng thái và hàm thuần mà không cần tạo bốn class. Quan trọng là **hợp đồng rõ và bất biến được thực thi**, không phải số method gắn trên object.

## 15. Các kỹ thuật refactoring phù hợp

| Vấn đề được xác nhận | Kỹ thuật phù hợp | Điều cần giữ |
| --- | --- | --- |
| Field chỉ dùng tạm trong một phương thức. | **Replace Temporary Field with Local Variable**, Extract Function. | Cùng phép tính và lỗi đầu vào. |
| Nhiều field tạm chỉ dùng trong một operation. | **Introduce Parameter Object** / context theo lần gọi. | Không để rò dữ liệu giữa các request. |
| Field chỉ có sau giai đoạn xác định. | **Discriminated union**, state-specific value, factory. | Các pha, điều kiện và transition đúng nghiệp vụ. |
| Một entity có vòng đời và identity quan trọng. | **Encapsulate Field**, state machine, aggregate có phương thức. | Không cho bypass bất biến/chuyển tiếp. |
| Các nhánh trạng thái có nhiều hành vi khác nhau. | Cân nhắc **State pattern** hoặc polymorphism khi đủ bằng chứng. | Tránh tạo hàng loạt class cho quy trình đơn giản. |
| Field nullable vì dữ liệu ngoại vi hoặc DB. | Mapper/parser theo trạng thái và hợp đồng. | Serialization, version và lỗi dữ liệu. |
| Cache tạm có vòng đời rõ. | Quản lý cache/invalidation; có thể giữ field. | Không tái sử dụng giá trị cũ sai chính sách. |

**Không có một kỹ thuật áp dụng cho mọi Temporary Field.** Một phép tính đơn lẻ nên bắt đầu từ biến cục bộ; một workflow nhiều bước có thể cần kiểu theo trạng thái; một cache có thể cần chính sách invalidation, không cần biến thành state machine miền.

## 16. Chỉ số và bằng chứng để ưu tiên sửa

| Tín hiệu | Phương pháp kiểm chứng | Giới hạn |
| --- | --- | --- |
| Số field chỉ có giá trị ở một số nhánh. | Lập bảng pha/field, tìm điểm ghi–đọc–reset. | Optional data hợp lệ không phải smell. |
| Số null checks lặp lại. | Đếm sau khi phân loại theo trách nhiệm. | Null check ở ranh giới dữ liệu vẫn cần. |
| Số tổ hợp trạng thái vô nghĩa. | Xem quan hệ giữa các field và trạng thái hợp lệ. | Không phải mọi tổ hợp đều có thể xảy ra trong luồng thực. |
| Số đường đi có thể gọi sai thứ tự. | Xem public API, test trái thứ tự, lỗi thực tế. | Có thể có orchestration bên ngoài bảo vệ, cần xác nhận. |
| Lỗi do dữ liệu cũ/alias giữa request. | Log, incident, test với instance tái sử dụng. | Không có lỗi ghi nhận chưa chứng minh an toàn. |
| Churn khi thêm một pha. | So số nơi phải sửa, khả năng exhaustive checking. | Thay đổi nghiệp vụ xuyên tầng vẫn có thể chạm nhiều file. |
| Độ khó test các bước riêng. | Xem cần mock/tạo state ra sao. | Các bước tích hợp vẫn cần test I/O riêng. |
| Chi phí tạo trạng thái mới. | Benchmark memory/latency nếu workflow lớn. | Không tối ưu sớm chỉ vì có object mới. |

Mục tiêu sau refactor không nhất thiết là **null check = 0**. Thước đo tốt hơn là **trong một hàm đã yêu cầu pha cụ thể, các field cần thiết có chắc chắn hợp lệ không**, và liệu lỗi gọi sai giai đoạn có dễ phát hiện hơn không.

## 17. Quy trình refactoring từng bước

### Bước 1 — Ghi lại các pha thực tế

Đọc yêu cầu nghiệp vụ, log và caller để biết quy trình có những trạng thái nào. Với checkout, việc “đã báo giá”, “đang giữ hàng”, “đã giữ hàng” và “đã xác nhận” có thật sự khác nhau không? Có cancel, hết hạn, retry, rollback không?

### Bước 2 — Lập bảng trường theo pha

Ghi **field nào bắt buộc**, **field nào không có nghĩa**, **field nào được phép tùy chọn** và ai tạo nó. Không tự áp đặt một trạng thái cho các field chỉ tình cờ xuất hiện cùng nhau.

### Bước 3 — Xác minh nguồn sở hữu và thời hạn sống

Một số field chỉ cần trong **một lời gọi**; chuyển chúng về biến cục bộ. Một số field tồn tại trong **một request**; truyền context rõ. Một số field đại diện **trạng thái miền bền vững**; cần mô hình vòng đời và persistence phù hợp.

### Bước 4 — Viết characterization và contract tests

Ghi nhận hành vi hiện tại cho các đường thành công, thiếu quote, thiếu hold, gọi sai thứ tự, quote hết hạn và đổi giỏ giữa các bước. Với hành vi cũ sai đặc tả, ghi nhận để sửa có chủ đích; không tuyên bố mọi kết quả cũ đều phải bảo toàn.

### Bước 5 — Chọn biểu diễn nhỏ nhất đủ ràng buộc

Một local variable, parameter object hoặc union theo pha thường đủ. Chỉ dùng State pattern hoặc nhiều subclass khi biến thể phức tạp thật, cần hành vi riêng và có lợi ích rõ ràng.

### Bước 6 — Thêm factory và mapper ở ranh giới

Đảm bảo dữ liệu từ HTTP/JSON/DB không thể trở thành trạng thái miền hợp lệ chỉ qua ép kiểu. Kiểm tra các trường bắt buộc theo pha, đơn vị tiền, timestamp, mã giữ chỗ và quy tắc bất biến.

### Bước 7 — Di chuyển caller từ từ

Thay lời gọi **setQuote / setReservation** trên instance dùng chung bằng các phép chuyển trạng thái trả giá trị mới, hoặc aggregate có hành vi tương đương. Khi chuyển các điểm vào của nhiều kênh, có thể giữ adapter tương thích tạm thời nhưng phải kiểm soát những đường có thể tạo trạng thái sai.

### Bước 8 — Kiểm tra tác dụng phụ và đồng thời

Với checkout, verify việc giữ hàng/chi tiền/lưu đơn thuộc về hệ thống nào, cần transaction hoặc idempotency ra sao. Type union chỉ bảo vệ API ở bộ nhớ và thời điểm biên dịch.

### Bước 9 — Đo lại

Hỏi: Có còn tình huống **holdId tồn tại nhưng quote không tồn tại** không? Có cần kiểm tra quote rỗng ở hàm chỉ nhận ReservedCheckout không? Đổi giỏ có làm quote cũ bị dùng lại không? Dữ liệu từ DB bị thiếu trường có bị từ chối đúng chỗ không?

Nếu hệ thống ổn hơn mà thiết kế không phức tạp quá mức, refactoring có cơ sở. Nếu chỉ thêm lớp và mapping nhưng không giảm các đường dùng sai, cần xem lại hướng giải quyết.

## 18. Những sai lầm thường gặp

### 18.1. Đổi field null thành giá trị mặc định giả

Đặt **holdId = "NONE"** hoặc **totalVnd = 0** để khỏi kiểm tra null có thể khiến hệ thống hiểu nhầm là đã có kết quả hợp lệ. Chỉ dùng default khi nghiệp vụ xác nhận đó là **giá trị thật sự có nghĩa**.

### 18.2. Dùng non-null assertion để làm compiler im lặng

Một dấu **!** không bảo vệ runtime, không kiểm soát thứ tự gọi và không giải quyết stale state. Phải thay đổi mô hình hoặc validation thích hợp.

### 18.3. Tạo một context khổng lồ cho mọi bước

Một **CheckoutEverythingContext** chứa mọi trường tùy chọn chỉ đổi nơi cất null từ service sang object khác. Hãy mô hình hóa **từng pha hợp lệ** và phạm vi tồn tại của dữ liệu.

### 18.4. Chuyển hết vào một state machine quá phức tạp

Nếu chỉ có hai biến cục bộ cho một phép nhân, bốn lớp trạng thái và nhiều transition có thể là **Premature Generalization**. Chọn cách đơn giản nhất giải quyết được rủi ro.

### 18.5. Bỏ qua serialization và phiên bản dữ liệu cũ

Một DB row nullable, API hoặc event cũ có thể vẫn tồn tại. Nếu mapper ném lỗi cho dữ liệu hợp lệ thuộc phiên bản trước mà không có kế hoạch, refactoring có thể thành breaking change. Cần hợp đồng và lộ trình di chuyển.

### 18.6. Coi state object là transaction

Tạo **ReservedCheckout** không tự giữ hàng; tạo **ConfirmedCheckout** không chứng minh thanh toán thành công. Cần kết quả từ hệ thống có thẩm quyền và cơ chế bền vững phù hợp.

### 18.7. Không kiểm tra khả năng tái sử dụng instance

Nếu vẫn giữ service mutable, một request mới có thể thừa hưởng **quote/holdId** của request trước nếu không reset đúng chỗ. Tách context theo request hoặc dùng state bất biến giúp giảm rủi ro, nhưng phải kiểm tra lifecycle thực của component.

### 18.8. Tạo union nhưng cho phép caller dựng trạng thái giả

Một caller có thể ép JSON thành **ReservedCheckout** rồi đi thẳng đến thanh toán. Cần ranh giới runtime validation và quyền kiểm soát trạng thái, không dựa vào type annotation ở phía client.

## 19. Liên hệ với các code smell khác

| Code smell | Mối liên hệ có thể xảy ra |
| --- | --- |
| **Long Method** | Một hàm lớn vừa tính quote, giữ hàng, xác nhận và kiểm tra tất cả field rỗng. |
| **Large Class** | Một service chứa dữ liệu tạm của nhiều pha, nhiều request và nhiều trách nhiệm. |
| **Duplicate Code** | Cùng null checks hoặc kiểm tra thứ tự được chép vào nhiều caller. |
| **Feature Envy** | Helper ngoài liên tục đọc và tự diễn giải state nội tại của workflow. |
| **Shotgun Surgery** | Thêm pha mới buộc sửa nhiều kiểm tra rỗng rải rác. |
| **Primitive Obsession** | Status là string rời rạc, holdId và amount không có ràng buộc rõ. |
| **Data Clumps** | quote, expiry, fee luôn đi cùng nhau và có thể là một khái niệm được đặt tên. |
| **Data Class** | Một object chỉ giữ field có setter công khai và không bảo vệ chuyển trạng thái. |
| **Premature Generalization** | Dựng state framework lớn cho một thuật toán chỉ cần local variable. |

Các mối liên hệ này chỉ gợi ý **giả thuyết chẩn đoán**. Không gộp hàng loạt refactor vì muốn xử lý nhiều tên smell cùng lúc. Hãy xác định hậu quả thực tế: dữ liệu sai, gọi sai thứ tự, khó test hay chi phí bảo trì tăng.

## 20. Bài tập tự đánh giá

### Bài A — Trường tạm trong phép tính đơn giản

Một class giữ **discountAmount** và **grossAmount** làm field, gán chúng trong **calculate()**, không có hàm nào dùng sau khi trả kết quả.

**Hướng phân tích:** Chuyển thành biến cục bộ là ứng viên tốt. Cần xác minh không có yêu cầu lưu kết quả hoặc cache, và test kết quả trước–sau. Không cần state machine.

### Bài B — Null có phải smell không?

Một **CustomerProfile** có **middleName?: string** vì người dùng không bắt buộc có tên đệm.

**Hướng phân tích:** Đây là dữ liệu tùy chọn thật. Xóa null hoặc tạo riêng trạng thái “có tên đệm” không mang lại lợi ích rõ ràng nếu không có bất biến hoặc hành vi theo pha.

### Bài C — Hold có trước quote

Một **CheckoutFlowLoose** cho phép gọi **setReservation("H-1")** trước **setQuote**.

**Hướng phân tích:** Đây là trạng thái vô nghĩa theo quy trình bài. Có thể dùng QuotedCheckout làm đầu vào của attachReservation, hoặc aggregate với chuyển tiếp được kiểm soát. Test phải nêu hành vi bị từ chối khi gọi sai thứ tự.

### Bài D — Đã đổi cart nhưng quote cũ còn

Người dùng thay mặt hàng, đối tượng cập nhật **cartId/subtotal**, nhưng **currentQuote** từ giỏ cũ vẫn còn; UI hiển thị tổng cũ.

**Hướng phân tích:** Lỗi nằm ở vòng đời dữ liệu và invalidation. Mô hình trạng thái trả **DRAFT mới** khi sửa giỏ, buộc báo giá lại trước khi giữ hàng; hoặc aggregate phải xóa/đánh dấu không còn hợp lệ quote cũ theo hợp đồng.

### Bài E — Tại sao union vẫn cần parser?

API nhận **{ kind: "RESERVED", holdId: "", quote: null }** rồi ép kiểu **as ReservedCheckout**.

**Hướng phân tích:** Union là ràng buộc tĩnh, dữ liệu runtime vẫn có thể sai. Cần validate đầy đủ các trường bắt buộc theo pha, xác nhận nguồn dữ liệu và từ chối những giá trị vi phạm bất biến.

### Bài F — Checkout đã confirmed nhưng thanh toán thất bại

Application service gọi **recordConfirmation** trước khi gọi payment gateway, sau đó gateway trả lỗi.

**Hướng phân tích:** Giai đoạn **CONFIRMED** được dùng quá sớm. Phải xác nhận kết quả từ hệ thống có thẩm quyền và quy trình bền vững trước khi biểu diễn trạng thái kết thúc; nếu có trạng thái đang xử lý, cần mô hình hóa nó riêng.

### Bài G — Hết hạn báo giá

Một quote có **expiresAtMs = 2.000** và **attachReservation** được gọi với **nowMs = 2.000**.

**Hướng phân tích:** Theo quy tắc bài, quote đã hết hạn vì điều kiện hợp lệ là **nowMs < expiresAtMs**. Test đúng tại biên giúp bắt lỗi **<** và **<=**. Với hệ thống thật, hệ thống giữ hàng phải kiểm tra thời hạn và điều kiện thực tế tại lúc thao tác.

### Bài H — Dùng cache có phải Temporary Field?

Một calculator giữ **cachedRate** và có cơ chế TTL, invalidation theo phiên bản, giới hạn phạm vi sử dụng và test cập nhật.

**Hướng phân tích:** Field có thể hợp lệ nếu đây là cache có chủ sở hữu và lợi ích đo được. Đừng xóa chỉ vì nó ban đầu undefined. Cần chú ý stale data và chính sách làm mới.

### Bài I — UI đang tải lại dữ liệu nhưng vẫn giữ dữ liệu cũ

Ứng dụng cho phép hiển thị **lastSuccessfulQuote** trong khi gọi báo giá mới. Đội thiết kế muốn LOADING không bao giờ chứa data.

**Hướng phân tích:** Đó có thể là hợp đồng UI sai. Cần mô hình thể hiện **đang tải lại và có dữ liệu cũ** nếu nghiệp vụ cho phép, thay vì ép dữ liệu biến mất chỉ để union đơn giản hơn.

### Bài J — Cập nhật đồng thời

Hai worker cùng đọc trạng thái QUOTED và đều nhận được hold từ hệ thống tồn kho, sau đó cùng ghi trạng thái RESERVED.

**Hướng phân tích:** Kiểu state không tự bảo vệ cạnh tranh. Cần kiểm soát idempotency, phiên bản, điều kiện cập nhật, xử lý hold dư hoặc bù trừ ở tầng tích hợp. Refactor mô hình object không thay thế giao dịch.

## 21. Checklist code review

Trước khi nhận xét một Temporary Field, hãy kiểm tra:

- **Thời điểm:** field xuất hiện, được sử dụng và mất ý nghĩa ở pha nào?
- **Ngữ nghĩa:** dữ liệu chưa có vì tùy chọn hợp lệ, chưa tải, cache hay chưa đạt trạng thái?
- **Quyền sở hữu:** field đang sống quá lâu trên một singleton/service được tái sử dụng không?
- **Trạng thái hợp lệ:** các field nullable có tạo ra những tổ hợp vô nghĩa không?
- **Điều kiện trước:** lời gọi nào yêu cầu một pha cụ thể, và chữ ký có thể phản ánh điều đó không?
- **Biểu diễn:** biến cục bộ, context một lần xử lý, union, aggregate hay state pattern là giải pháp nhỏ nhất đủ dùng?
- **Xác thực:** các factory và mapper có kiểm tra dữ liệu từ ranh giới runtime không?
- **Tác dụng phụ:** hàm chuyển tiếp có bị nhầm với việc đã giao dịch thành công không?
- **Đồng thời:** chuyển trạng thái được kiểm soát ở persistence và dịch vụ ngoài không?
- **Test:** có test các trường hợp sai thứ tự, quá hạn, thiếu dữ liệu, stale state và biên không?
- **Tương thích:** schema, API hoặc event phiên bản cũ có còn được hỗ trợ không?
- **Kết quả:** sau refactor, các hàm theo pha có thực sự bớt kiểm tra rỗng và dễ hiểu hơn không?

Một mô tả đề xuất refactoring rõ ràng có thể viết:

> **Dấu hiệu:** CheckoutFlow lưu currentQuote, holdId và orderId dưới dạng các field tùy chọn trên instance dùng qua nhiều bước.  
> **Vấn đề được xác nhận:** caller có thể ghi hold trước quote; đổi giỏ không làm quote cũ hết hiệu lực; nhiều method lặp kiểm tra null.  
> **Hợp đồng cần giữ:** báo giá hợp lệ trước khi giữ hàng; hạn quote phải còn hiệu lực; chỉ xác nhận khi thao tác ngoài đã thành công.  
> **Phương án:** tách DRAFT, QUOTED, RESERVED, CONFIRMED bằng union và các hàm chuyển tiếp; đưa dữ liệu chỉ dùng trong một lời gọi về biến cục bộ.  
> **Lưới an toàn:** unit test chuyển trạng thái và biên thời hạn, contract test parser, integration test reservation và cập nhật bền vững.  
> **Tiêu chí:** caller ở pha RESERVED có quote và holdId hợp lệ mà không cần tự kiểm tra hai field nullable rời rạc.

## Kết luận

Temporary Field đáng nghi khi **một đối tượng giữ dữ liệu chỉ có ý nghĩa trong một đoạn ngắn của quá trình**, làm phần còn lại phải đoán trạng thái qua nhiều trường null và kiểm tra thứ tự thao tác bằng những điều kiện rải rác. Cách khắc phục tùy nguyên nhân: **biến cục bộ** cho dữ liệu chỉ dùng trong một phép tính, **context theo lần gọi** cho dữ liệu ngắn hạn, hoặc **mô hình giai đoạn có tên** khi quy trình có vòng đời rõ ràng.

Discriminated union, factory và API theo trạng thái giúp diễn đạt **điều gì có thể tồn tại ở từng pha**, qua đó giảm null checks trong những hàm đã biết trạng thái. Nhưng null vẫn có chỗ đứng khi dữ liệu thực sự tùy chọn; ràng buộc kiểu không thay thế validation runtime, kiểm soát concurrency, idempotency hoặc giao dịch ngoài.

**Hãy kiểm chứng ngữ cảnh, kiểm thử trường hợp biên và xác định quyền sở hữu trước khi refactor. Mục tiêu là khiến trạng thái hợp lệ dễ biểu diễn, trạng thái sai khó tạo và vòng đời dễ theo dõi — không phải xóa mọi giá trị rỗng bằng bất kỳ giá nào.**
