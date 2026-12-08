# Nhận diện chia hàm cơ học làm luồng xử lý bị phân mảnh

Khi gặp một **Long Method** (hàm quá dài), lời khuyên phổ biến là chia hàm thành nhiều hàm nhỏ. Điều đó có thể hữu ích, nhưng không phải cứ rút ngắn thân hàm là mã dễ hiểu hơn. Một phương thức 70 dòng có thể kể trọn một quy trình mạch lạc; sau khi bị chia thành 15 hàm chỉ gồm một hoặc hai dòng, người đọc có thể phải mở liên tục nhiều định nghĩa, lần theo biến trạng thái dùng chung và ghi nhớ thứ tự gọi để hiểu cùng quy trình đó.

Hiện tượng này gọi là **luồng xử lý bị phân mảnh do chia hàm cơ học**: những đoạn mã được trích ra vì độ dài hoặc hình dạng cú pháp, trong khi ranh giới mới không biểu đạt được một trách nhiệm, quy tắc hoặc khái niệm có ích. Bài học thuộc chủ đề **Hàm quá dài** này tập trung vào cách nhận diện sự phân mảnh, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn kỹ thuật refactoring phù hợp. Nó cũng liên quan tới **Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**, vì cách phân chia hàm có thể làm rõ hoặc làm rối nơi sở hữu hành vi.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt việc chia hàm theo **ranh giới trách nhiệm** với chia hàm chỉ để đạt ngưỡng số dòng.
2. Nhận ra các dấu hiệu của phân mảnh: tên hàm không mang ý nghĩa, quá nhiều lần chuyển ngữ cảnh, truyền tham số lòng vòng, trạng thái trung gian dùng chung và phụ thuộc thứ tự gọi.
3. Phân tích cách một thay đổi nghiệp vụ lan qua chuỗi hàm và ảnh hưởng tới khả năng đọc, kiểm thử, sửa lỗi.
4. So sánh cùng một quy trình trước khi chia, sau khi chia cơ học và sau khi tách theo khái niệm nghiệp vụ.
5. Dùng test, lịch sử thay đổi và các phép đo hỗ trợ để quyết định giữ nguyên, gộp lại, đổi tên, trích xuất hay chuyển trách nhiệm.

## 2. Vì sao tách nhiều hàm vẫn có thể khó bảo trì?

### 2.1. Long Method chỉ là dấu hiệu khởi đầu

**Long Method** là code smell xuất hiện khi một hàm dài đến mức người đọc khó nắm mục đích, các nhánh, biến trung gian hoặc tác dụng phụ. Độ dài có thể gợi ý những trách nhiệm bị trộn, nhưng **không tự chứng minh** thiết kế sai. Một thuật toán tuần tự 50 dòng rõ ràng có thể ít khó khăn hơn 10 hàm rải trong 5 file.

**Extract Method/Extract Function** là kỹ thuật đưa một đoạn mã vào hàm riêng, đặt tên, định nghĩa đầu vào và đầu ra. Thành công của kỹ thuật không chỉ là số dòng trong hàm gốc giảm; nó phải giúp biểu đạt rõ hơn **ý định**, **ranh giới dữ liệu**, **trách nhiệm** hoặc **khả năng kiểm chứng**.

### 2.2. Phân mảnh là gì?

Một luồng xử lý bị phân mảnh khi để hiểu hành vi cơ bản, người đọc phải:

- Đi từ một hàm điều phối sang nhiều hàm nhỏ chỉ để hiểu phép gán hoặc biểu thức rất đơn giản.
- Truy tìm một giá trị qua nhiều lần ghi/đọc ở những helper không nhận và trả về dữ liệu rõ ràng.
- Ghi nhớ thứ tự gọi bí mật: hàm B chỉ đúng nếu hàm A đã thiết lập vài field.
- Mở nhiều file hoặc lớp dù tất cả bước thuộc cùng một quyết định và thường phải thay đổi cùng nhau.
- Ghép lại cả chuỗi lời gọi để tìm vị trí xử lý lỗi, làm tròn, transaction hoặc điều kiện rẽ nhánh.

Điều này làm tăng **chi phí đọc hiểu và chuyển ngữ cảnh**. Người đọc không thấy được dữ liệu chuyển từ trạng thái nào sang trạng thái nào ngay tại chỗ mà phải xây dựng lại một sơ đồ trong đầu. Nếu phải sửa một quy tắc, họ có thể cần chạm nhiều helper hoặc kiểm tra các ràng buộc ngầm giữa chúng.

### 2.3. Ranh giới tốt và ranh giới cơ học

| Cách tách | Đặc điểm | Hệ quả khi đọc hoặc sửa |
| --- | --- | --- |
| Theo trách nhiệm/ý định | Tên hàm mô tả một quyết định có ý nghĩa; đầu vào và kết quả rõ; có hợp đồng | Người đọc hiểu được luồng ở mức cao và chỉ mở phần cần sửa |
| Theo đơn vị thuật toán có nghĩa | Trích một bước có điều kiện, bất biến hoặc độ phức tạp riêng cần kiểm chứng | Có thể test hoặc lập luận riêng, ngay cả khi chỉ gọi một nơi |
| Theo số dòng hoặc từng phép gán | Các helper như **setA**, **updateB**, **step1** chỉ che một biểu thức; không tạo khái niệm mới | Muốn hiểu phải nhảy qua lại, đôi khi tốn công hơn để đọc mã gốc |
| Theo tham số bị lặp ở nhiều nơi | Tạo đối tượng **Context** rồi các hàm nối tiếp tự thay đổi cùng object | Quan hệ dữ liệu và điều kiện thứ tự bị giấu; trạng thái trung gian có thể không hợp lệ |
| Theo ranh giới file/lớp tùy ý | Một phép tính đơn giản bị chuyển qua nhiều service/helper | Dễ sinh coupling không cần thiết và khó xác định nơi sở hữu quy tắc |

Các hàng là **tín hiệu đánh giá**, không phải luật cứng. Một hàm rất ngắn vẫn có thể cần thiết khi nó đặt tên cho quy tắc quan trọng, làm adapter cho giao thức khác hoặc bảo vệ một bất biến.

## 3. Dấu hiệu nhận diện chia hàm máy móc

### 3.1. Hàm điều phối trông gọn nhưng không nói được luồng

~~~ts
function calculate(input: Input): Output {
  const context = init(input);
  step1(context);
  step2(context);
  step3(context);
  finish(context);
  return context.result!;
}
~~~

Đây là **ví dụ cấu trúc**; các kiểu **Input**, **Output** và helper được lược bỏ có chủ ý. Ở đoạn này, thân hàm gốc ngắn nhưng những cái tên **step1**, **step2**, **finish** không thể hiện điều gì đang được quyết định. Người đọc phải mở các helper trước khi hiểu dù chỉ là đường đi chính.

Đối chiếu với một luồng có chủ đích:

~~~ts
function calculateQuote(input: QuoteInput): Quote {
  const subtotalCents = calculateSubtotalCents(input.items);
  const discountCents = calculateDiscountCents(
    subtotalCents,
    input.customerTier
  );
  const shippingFeeCents = calculateShippingFeeCents(subtotalCents);
  return buildQuote(subtotalCents, discountCents, shippingFeeCents);
}
~~~

Các tên ở ví dụ thứ hai giúp đọc được **những quyết định** trong luồng ngay tại điểm gọi. Tuy nhiên, **buildQuote** cũng chỉ đáng trích xuất nếu nó có ràng buộc hoặc hành vi đáng đặt tên; nếu chỉ là trả về một object đơn giản, viết trực tiếp object trong **calculateQuote** có thể dễ đọc hơn.

### 3.2. Helper dùng chung trạng thái thay đổi được

Hàm **prepareDiscount(context)** có thể đọc **context.subtotalCents** được gán bởi **sumItems(context)**, sau đó **finalize(context)** lại đọc **context.discountCents**. Không có thông tin này trong chữ ký, nên người đọc phải nhớ cả chuỗi hành động.

Đây là **phụ thuộc vào thứ tự thời gian (temporal coupling)**. Nếu ai đó gọi helper sai thứ tự hoặc tái sử dụng riêng một helper, chương trình có thể đọc giá trị chưa được khởi tạo. Trích xuất như vậy có thể làm phát sinh nhiều trạng thái trung gian không hợp lệ dù hàm ban đầu không có vấn đề đó.

### 3.3. Tham số đi vòng hoặc biến tạm bị biến thành field

Một dấu hiệu khác là trích một đoạn mã cần tới sáu hoặc bảy biến cục bộ, rồi thêm tất cả vào chữ ký hàm hoặc đưa chúng thành thuộc tính của class chỉ để khỏi truyền tham số. Số lượng tham số lớn **không tự động** là vấn đề; điều đáng hỏi là nhóm dữ liệu đó có biểu đạt một khái niệm thực hay chỉ là **các biến tạm vốn chỉ sống trong một luồng**.

Nếu một helper không có đầu ra rõ ràng và chỉ thay đổi vài field trong object dùng chung, việc đọc luồng dữ liệu sẽ khó hơn. Ngược lại, gom những giá trị **thực sự cấu thành một đối tượng nghiệp vụ** thành kiểu riêng có thể rất hợp lý.

### 3.4. Tên helper mô tả cú pháp thay vì ý định

Các tên **assignTotal**, **increaseValue**, **doCheck**, **handleResult**, **moveData** có thể chỉ là bản dịch của dòng code bên trong. Nếu tên chỉ cho biết **cú pháp thực hiện** mà không diễn đạt **lý do hoặc quy tắc**, việc tách riêng thường không tạo thêm thông tin.

Ví dụ, tên **calculateGoldDiscountCents** giải thích một chính sách; tên **multiplySubtotalByPointOne** mô tả một phép nhân, trong khi tỷ lệ 10% còn có thể thay đổi. Tên theo quy tắc thường giúp định vị nơi sửa và viết test.

### 3.5. Trách nhiệm bị rải sang nhiều lớp hoặc file

Khi các helper cùng cần sửa để thay đổi một quy tắc, nhưng chúng nằm ở các service hoặc utility khác nhau, phân mảnh có thể dẫn tới **Shotgun Surgery**. Một class tập hợp hàng chục helper không liên quan lại có thể dẫn tới **Large Class**. Khi nhiều module tự viết lại bước nhỏ tương tự để khỏi đi qua chuỗi helper, **Duplicate Code** xuất hiện.

Điều cần tìm là **lý do thay đổi có bị phân tán hay không**, không phải số lượng hàm hoặc file lớn hay nhỏ.

## 4. Tình huống xuyên suốt: tính tổng tiền của giỏ hàng

Giả sử hệ thống bán hàng có yêu cầu sau:

1. Giỏ hàng phải có ít nhất một mặt hàng; số lượng từng mặt hàng là số nguyên dương, đơn giá là số nguyên không âm.
2. Tính tổng tiền hàng theo **đơn vị xu**; nếu phép tính vượt giới hạn số nguyên an toàn, báo lỗi.
3. Khách hàng **Gold** được giảm **10% tổng tiền hàng**; khách **Regular** không được giảm. Số tiền giảm được làm tròn tới một xu.
4. Đơn được miễn phí vận chuyển khi **tổng tiền hàng trước giảm** từ **10.000 xu** trở lên; nếu thấp hơn, phí là **500 xu**.
5. Tổng thanh toán bằng tiền hàng trừ giảm giá cộng phí vận chuyển; ví dụ chưa xét thuế hay voucher.

Đây là một bài toán đủ nhỏ để quan sát tác động của việc chia hàm mà không cần database hoặc giao tiếp mạng. Những số liệu và điều kiện trên là **giả định cho ví dụ**, không phải quy tắc áp dụng cho mọi hệ thống.

### 4.1. Bản gốc: nhiều bước nhưng vẫn đọc được liền mạch

~~~ts
type CartItem = {
  unitPriceCents: number;
  quantity: number;
};

type CustomerTier = "regular" | "gold";

type QuoteInput = {
  items: CartItem[];
  customerTier: CustomerTier;
};

type Quote = {
  subtotalCents: number;
  discountCents: number;
  shippingFeeCents: number;
  totalCents: number;
};

function quoteCart(input: QuoteInput): Quote {
  if (input.items.length === 0) throw new Error("EMPTY_CART");

  let subtotalCents = 0;
  for (const item of input.items) {
    if (
      !Number.isSafeInteger(item.unitPriceCents) ||
      item.unitPriceCents < 0 ||
      !Number.isSafeInteger(item.quantity) ||
      item.quantity <= 0
    ) {
      throw new Error("INVALID_ITEM");
    }

    subtotalCents += item.unitPriceCents * item.quantity;
    if (!Number.isSafeInteger(subtotalCents)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
  }

  const discountCents = input.customerTier === "gold"
    ? Math.round(subtotalCents * 0.1)
    : 0;
  const shippingFeeCents = subtotalCents >= 10_000 ? 0 : 500;
  const totalCents = subtotalCents - discountCents + shippingFeeCents;

  return { subtotalCents, discountCents, shippingFeeCents, totalCents };
}
~~~

Đoạn code trên gồm những **giai đoạn có thể nhận ra**: kiểm tra dữ liệu và cộng tiền hàng, tính giảm giá, tính phí, kết hợp kết quả. Tất cả nằm trong một hàm nên người đọc có thể theo dõi dòng dữ liệu từ trên xuống dưới.

Không nên kết luận nó cần tách chỉ vì đếm thấy nhiều dòng. Nếu nhóm liên tục sửa chính sách giảm giá hoặc vận chuyển độc lập, việc trích các quy tắc đó thành những hàm có tên và hợp đồng riêng có thể hữu ích. Nếu luồng ngắn, ổn định và dễ đọc, giữ nguyên cũng có thể là lựa chọn tốt.

### 4.2. Chia cơ học: thân hàm ngắn hơn, trạng thái khó lần theo hơn

Giả sử mục tiêu duy nhất của người sửa là “mỗi hàm không quá vài dòng”. Họ tạo một context và tách mọi thao tác thành helper:

~~~ts
type QuoteContext = {
  input: QuoteInput;
  subtotalCents: number;
  discountCents?: number;
  shippingFeeCents?: number;
  totalCents?: number;
};

function initContext(input: QuoteInput): QuoteContext {
  return { input, subtotalCents: 0 };
}

function checkItems(ctx: QuoteContext): void {
  if (ctx.input.items.length === 0) throw new Error("EMPTY_CART");
}

function addLine(ctx: QuoteContext, item: CartItem): void {
  if (
    !Number.isSafeInteger(item.unitPriceCents) ||
    item.unitPriceCents < 0 ||
    !Number.isSafeInteger(item.quantity) ||
    item.quantity <= 0
  ) {
    throw new Error("INVALID_ITEM");
  }
  ctx.subtotalCents += item.unitPriceCents * item.quantity;
  if (!Number.isSafeInteger(ctx.subtotalCents)) {
    throw new Error("AMOUNT_OVERFLOW");
  }
}

function setDiscount(ctx: QuoteContext): void {
  ctx.discountCents = ctx.input.customerTier === "gold"
    ? Math.round(ctx.subtotalCents * 0.1)
    : 0;
}

function setShipping(ctx: QuoteContext): void {
  ctx.shippingFeeCents = ctx.subtotalCents >= 10_000 ? 0 : 500;
}

function setTotal(ctx: QuoteContext): void {
  ctx.totalCents =
    ctx.subtotalCents - ctx.discountCents! + ctx.shippingFeeCents!;
}

function toQuote(ctx: QuoteContext): Quote {
  return {
    subtotalCents: ctx.subtotalCents,
    discountCents: ctx.discountCents!,
    shippingFeeCents: ctx.shippingFeeCents!,
    totalCents: ctx.totalCents!
  };
}

function quoteCartFragmented(input: QuoteInput): Quote {
  const ctx = initContext(input);
  checkItems(ctx);
  for (const item of input.items) addLine(ctx, item);
  setDiscount(ctx);
  setShipping(ctx);
  setTotal(ctx);
  return toQuote(ctx);
}
~~~

Phiên bản này **có thể cho cùng kết quả** nếu luôn gọi đúng thứ tự. Nhưng sự “gọn” của hàm **quoteCartFragmented** che đi nhiều chi phí:

| Quan sát | Vì sao gây phân mảnh? |
| --- | --- |
| **setTotal** không nhận số tiền và tỷ lệ/chiết khấu làm tham số | Phải biết những helper nào đã ghi vào **ctx** |
| Các field **discountCents**, **shippingFeeCents**, **totalCents** có thể chưa tồn tại | Context có nhiều trạng thái trung gian không hợp lệ |
| Dấu **!** bỏ kiểm tra undefined của TypeScript | Hợp đồng phụ thuộc thứ tự đang được người viết cam kết bằng tay |
| Các helper **setDiscount**, **setShipping**, **setTotal** chỉ sửa chung một object | Dữ liệu đầu ra không thể thấy ở chữ ký; khó tái sử dụng độc lập |
| **toQuote** chỉ chép field sang object | Có thêm điểm phải mở mà chưa thêm khái niệm nghiệp vụ |
| Thay thứ tự **setTotal** trước **setShipping** | Có thể tạo **NaN** ở runtime do phép toán với undefined |

Dấu **!** là toán tử *non-null assertion* của TypeScript: nó chỉ làm TypeScript chấp nhận rằng giá trị không phải undefined/null, **không thêm kiểm tra runtime**. Vì vậy cách dùng này che một hợp đồng mong manh. Ví dụ cố ý minh họa **thiết kế có vấn đề**, không phải mẫu triển khai được khuyến nghị.

Một thay đổi “phí vận chuyển miễn từ 12.000 xu” sẽ buộc người sửa tìm đúng **setShipping**; nhưng để bảo đảm quy tắc áp dụng trên tổng tiền trước giảm, họ còn phải hiểu **addLine**, **setDiscount**, **setTotal** và trình tự thực thi. Việc tách đã làm tăng công đọc hiểu dù logic toán học gần như không đổi.

### 4.3. Minh họa quan hệ phụ thuộc ẩn

~~~mermaid
flowchart TD
    A["quoteCartFragmented"] --> B["initContext"]
    B --> C["checkItems"]
    C --> D["addLine: ghi subtotal"]
    D --> E["setDiscount: đọc subtotal, ghi discount"]
    E --> F["setShipping: đọc subtotal, ghi shipping"]
    F --> G["setTotal: đọc nhiều field, ghi total"]
    G --> H["toQuote: đọc tất cả field"]
~~~

Sơ đồ có vẻ tuyến tính, nhưng những phụ thuộc về dữ liệu (ai ghi field nào và bước sau cần field nào) **không được thể hiện trong chữ ký helper**. Nếu tách các helper sang nhiều file, chi phí điều hướng còn tăng. Đây là một dấu hiệu của **temporal coupling** do refactoring tạo ra.

## 5. Tách theo ý định: giữ luồng rõ và đóng gói chính sách

Một hướng khác là giữ hàm điều phối đủ ngắn để nhìn ra công thức tổng quát, đồng thời trích những **quyết định có thể thay đổi riêng**. Đoạn code dưới đây dùng lại các kiểu **CartItem**, **CustomerTier**, **QuoteInput** và **Quote** ở phần trước.

~~~ts
function calculateSubtotalCents(items: readonly CartItem[]): number {
  if (items.length === 0) throw new Error("EMPTY_CART");

  let subtotalCents = 0;
  for (const item of items) {
    if (
      !Number.isSafeInteger(item.unitPriceCents) ||
      item.unitPriceCents < 0 ||
      !Number.isSafeInteger(item.quantity) ||
      item.quantity <= 0
    ) {
      throw new Error("INVALID_ITEM");
    }
    subtotalCents += item.unitPriceCents * item.quantity;
    if (!Number.isSafeInteger(subtotalCents)) {
      throw new Error("AMOUNT_OVERFLOW");
    }
  }
  return subtotalCents;
}

function calculateDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  return tier === "gold" ? Math.round(subtotalCents * 0.1) : 0;
}

function calculateShippingFeeCents(subtotalCents: number): number {
  return subtotalCents >= 10_000 ? 0 : 500;
}

function quoteCart(input: QuoteInput): Quote {
  const subtotalCents = calculateSubtotalCents(input.items);
  const discountCents = calculateDiscountCents(
    subtotalCents, input.customerTier
  );
  const shippingFeeCents = calculateShippingFeeCents(subtotalCents);

  return {
    subtotalCents,
    discountCents,
    shippingFeeCents,
    totalCents: subtotalCents - discountCents + shippingFeeCents
  };
}
~~~

Ở đây:

- **calculateSubtotalCents** chịu trách nhiệm xác thực dữ liệu liên quan và tính tổng, trả về một giá trị rõ ràng thay vì âm thầm thay đổi context.
- **calculateDiscountCents** biểu đạt **chính sách giảm giá**, có đầu vào và kết quả rõ; có thể kiểm thử các hạng khách độc lập.
- **calculateShippingFeeCents** sở hữu **điều kiện miễn phí vận chuyển**, khác lý do thay đổi với giảm giá.
- **quoteCart** hiển thị luồng tổng quát và cách kết hợp các quyết định, không đẩy việc dựng một object đơn giản sang helper khác.

Hàm **calculateDiscountCents** chỉ gồm một biểu thức nhưng **vẫn có ý nghĩa** nếu quy tắc giảm giá là chính sách cần đặt tên hoặc thường thay đổi độc lập. Nếu chính sách rất đơn giản, ổn định và chỉ được dùng trong một ngữ cảnh, nhóm cũng có thể giữ biểu thức ngay trong hàm **quoteCart**. Tên mang ý nghĩa là lý do để xem xét tách; **không bắt buộc phải tách**.

### 5.1. Dòng dữ liệu tường minh

~~~mermaid
flowchart LR
    A["Cart items"] --> B["calculateSubtotalCents"]
    B --> C["subtotalCents"]
    C --> D["calculateDiscountCents"]
    C --> E["calculateShippingFeeCents"]
    D --> F["discountCents"]
    E --> G["shippingFeeCents"]
    C --> H["quoteCart: tạo Quote"]
    F --> H
    G --> H
~~~

Các hàm tính giá nhận giá trị và **trả kết quả**. Chúng không yêu cầu một context được chuẩn bị bởi lời gọi khác. Người đọc hiểu được luồng nghiệp vụ ngay trong hàm **quoteCart**, và chỉ mở helper khi cần xem công thức cụ thể.

### 5.2. Ba phiên bản được đánh giá theo mục tiêu thay đổi

| Khía cạnh | Một hàm mạch lạc | Chia cơ học | Tách có chủ đích |
| --- | --- | --- | --- |
| Đọc đường đi chính | Thấy toàn bộ các bước tại chỗ | Phải lần qua nhiều helper | Thấy trình tự qua tên chính sách |
| Dòng dữ liệu | Chủ yếu dùng biến cục bộ | Dùng chung context thay đổi được | Truyền dữ liệu qua đầu vào/đầu ra |
| Đổi chính sách giảm giá | Mở một hàm có nhiều phần | Phải biết helper và thứ tự | Mở đúng hàm chính sách |
| Test riêng chính sách | Có thể phải gọi toàn bộ hàm | Helper đòi dựng context đúng trạng thái | Có thể test hàm chính sách độc lập |
| Rủi ro thiết kế | Có thể dài dần theo tính năng | Temporal coupling, trạng thái trung gian, điều hướng | Có thêm hàm nhưng mang tên và hợp đồng rõ |
| Có cần thay đổi ngay? | Tùy mức khó thật | Nên xem lại ranh giới khi có chi phí thực | Phù hợp nếu các chính sách có lý do thay đổi riêng |

Không thể kết luận phiên bản thứ ba luôn vượt trội cho mọi kích thước hệ thống. Bảng so sánh tập trung vào **sự rõ ràng của trách nhiệm và luồng dữ liệu**, không dựa trên số dòng code.

## 6. Khi nào việc chia nhỏ thực sự giúp đọc tốt hơn?

Có những tình huống helper ngắn là công cụ diễn đạt tốt, ngay cả khi chỉ được gọi một lần:

### 6.1. Tên helper đặt tên cho một quyết định nghiệp vụ

Một điều kiện có thể rất ngắn nhưng khó hiểu khi viết trực tiếp:

~~~ts
if (order.paid && !order.cancelled && order.totalCents >= 10_000) {
  releaseShipment(order);
}
~~~

Nếu nghiệp vụ có khái niệm **đủ điều kiện giao hàng**, một hàm được đặt tên có thể làm rõ:

~~~ts
function canReleaseShipment(order: Order): boolean {
  return order.paid &&
    !order.cancelled &&
    order.totalCents >= 10_000;
}

if (canReleaseShipment(order)) {
  releaseShipment(order);
}
~~~

**Order** ở đây là kiểu minh họa có ba thuộc tính nêu trong điều kiện. Việc trích xuất có ích nếu **canReleaseShipment** thực sự biểu diễn chính sách và tên phản ánh đúng điều kiện. Nếu ngưỡng 10.000 xu chỉ là dữ liệu thử nghiệm hoặc điều kiện không thuộc quy tắc giao hàng, đặt tên như vậy có thể tạo hiểu lầm.

### 6.2. Một đoạn có bất biến hoặc thuật toán riêng

Ví dụ xử lý chữ ký số, phân tích cú pháp hoặc tính điểm rủi ro có thể cần một hàm riêng dù logic hiện đang nhỏ. Lợi ích là bảo vệ hợp đồng và test riêng: dữ liệu nào hợp lệ, loại lỗi nào, thuật toán có thể thay thế hoặc nâng cấp ra sao.

### 6.3. Một đoạn chứa tác dụng phụ cần cô lập

Lưu dữ liệu, gửi thông báo, cập nhật cache và gọi API là các thao tác có ranh giới lỗi khác nhau. Tách thành phần thích hợp có thể giảm phụ thuộc và giúp test. Tuy nhiên, **đổi vị trí lời gọi hoặc transaction** trong quá trình tách có thể thay đổi hành vi quan sát được.

### 6.4. Một đoạn thật sự được nhiều nơi sử dụng theo cùng quy tắc

Nếu checkout và hóa đơn sử dụng cùng chính sách chiết khấu, trích chính sách ra một nơi có thể tránh **Duplicate Code**. Nhưng hai đoạn cùng nhân 10% chưa chắc là cùng một tri thức nghiệp vụ; nếu lý do thay đổi khác nhau thì dùng chung một helper có thể gây coupling sai.

## 7. Khi nào nên giữ các bước gần nhau?

Không phải mọi chuỗi thao tác đều cần một hàm riêng cho mỗi bước. Có những bước người đọc **cần thấy cạnh nhau** để hiểu đúng:

- **Cặp kiểm tra rồi cập nhật** cùng bảo vệ một bất biến.
- **Một chuỗi biến đổi thuật toán** mà ý nghĩa chỉ rõ khi thấy thứ tự và giá trị trung gian.
- **Các bước trong một transaction** cần được xem xét như một đơn vị nguyên tử.
- **Nhánh xử lý lỗi và dọn dẹp tài nguyên** cần được đặt cạnh thao tác phát sinh lỗi để dễ hiểu giới hạn bảo đảm.
- **Biểu thức dựng kết quả đơn giản** ngay sau khi các giá trị cần thiết đã được tính.

### 7.1. Ví dụ transaction: không được chia đến mức mất ranh giới nguyên tử

Giả sử yêu cầu ứng dụng là **trừ số lượng tồn kho và lưu đơn trong cùng transaction**. Đoạn mã minh họa sau giữ ranh giới nghiệp vụ nhìn thấy được:

~~~ts
async function placeOrder(
  request: PlaceOrderRequest,
  transaction: TransactionRunner
): Promise<SavedOrder> {
  return transaction.run(async tx => {
    await reserveInventory(tx, request.items);
    return saveOrder(tx, request);
  });
}
~~~

**PlaceOrderRequest**, **TransactionRunner**, **SavedOrder** và các thao tác kho/lưu là các hợp đồng minh họa của hệ thống. Điểm quan trọng: **reserveInventory** và **saveOrder** chạy trong **cùng tx**, và thứ tự là một phần của hành vi.

Nếu tách thành **prepareOrder()**, **doStock()**, **finishOrder()** rồi khiến mỗi helper tự mở transaction riêng, tính nguyên tử có thể mất. Nếu một người đặt **gửi email** vào giữa transaction hoặc chuyển ra ngoài mà không xem lại chiến lược thất bại và retry, hành vi cũng có thể đổi. Chia hàm chỉ là refactoring khi **hợp đồng, lỗi, thứ tự tác dụng phụ và ranh giới transaction được giữ nguyên**.

### 7.2. Hàm điều phối hợp lý vẫn có nhiều lời gọi

Một use case có thể gọi **validateRequest**, **quoteOrder**, **persistOrder** và **scheduleReceipt** vì nó sở hữu **quy trình**, còn các phần khác sở hữu **chính sách** hoặc **tích hợp**. Đây không mặc nhiên là phân mảnh. Cần kiểm tra helper có giao diện rõ và trách nhiệm ổn định hay chỉ là một chuỗi bước không thể hiểu nếu chưa mở từng hàm.

## 8. Dấu hiệu để quyết định gộp lại hoặc tách tiếp

Đánh giá qua một yêu cầu thực tế thay vì dựa vào độ dài đơn lẻ:

| Câu hỏi | Tín hiệu nên xem lại ranh giới | Hành động ứng viên |
| --- | --- | --- |
| Có đọc được ý định ngay tại điểm gọi không? | Tên như **doA**, **setValue**, **executeStep**; phải mở mọi helper | Đổi tên theo nghiệp vụ hoặc gộp các helper không mang ý nghĩa |
| Dữ liệu đi qua ranh giới thế nào? | Các helper liên tiếp chỉ sửa field trong context | Đổi thành tham số và giá trị trả về, hoặc giữ phép biến đổi cục bộ |
| Một helper có dùng được độc lập không? | Chỉ chạy đúng sau hai hoặc ba lời gọi khác | Hợp nhất nhóm bước, thiết kế API bảo vệ trạng thái hợp lệ |
| Những bước nào thay đổi cùng một lý do? | Sửa quy tắc A phải chỉnh nhiều helper trong các file khác nhau | Tập trung nguồn sở hữu A |
| Người đọc phải chuyển file/định nghĩa bao nhiêu lần? | Nhiều lần chỉ để hiểu một phép tính ngắn | Đặt bước liên quan gần nhau; bỏ tầng ủy quyền không có giá trị |
| Test mô tả được hành vi không? | Test đòi chuẩn bị context ở trạng thái khó hiểu hoặc gọi helper theo thứ tự | Test qua hợp đồng nghiệp vụ; loại bỏ trạng thái trung gian không hợp lệ |
| Các helper có ranh giới lỗi/tác dụng phụ riêng không? | Việc gộp sẽ làm khó quản lý lỗi hoặc thay đổi transaction | Giữ ranh giới cần thiết và làm rõ hợp đồng |

**Gộp hàm (Inline Method/Inline Function)** có thể là kỹ thuật phù hợp nếu helper chỉ giấu một biểu thức hiển nhiên và tên không thêm ý nghĩa. **Extract Function** phù hợp khi đoạn có một trách nhiệm độc lập hoặc chính sách đáng đặt tên. **Move Method** phù hợp nếu hành vi cần dữ liệu/bất biến của một đối tượng khác. **Extract Class** chỉ nên chọn khi có nhóm trách nhiệm thật sự khác nhau, không phải để “chứa các helper”.

## 9. Kiểm chứng bằng test, lịch sử thay đổi và chỉ số

### 9.1. Test trước khi sửa cấu trúc

Với ví dụ tính giá, test nên bảo vệ **đầu ra, điều kiện biên và lỗi**, không buộc vào số lượng helper:

~~~ts
import assert from "node:assert/strict";

const goldCart: QuoteInput = {
  customerTier: "gold",
  items: [{ unitPriceCents: 3_000, quantity: 3 }]
};

assert.deepEqual(quoteCart(goldCart), {
  subtotalCents: 9_000,
  discountCents: 900,
  shippingFeeCents: 500,
  totalCents: 8_600
});

assert.deepEqual(quoteCart({
  customerTier: "regular",
  items: [{ unitPriceCents: 10_000, quantity: 1 }]
}), {
  subtotalCents: 10_000,
  discountCents: 0,
  shippingFeeCents: 0,
  totalCents: 10_000
});

assert.throws(
  () => quoteCart({ items: [], customerTier: "gold" }),
  /EMPTY_CART/
);
~~~

Những assertion trên minh họa kết quả của **phiên bản bản gốc hoặc phiên bản đã tách theo ý định** (mỗi phiên bản được dùng riêng, vì cùng khai báo tên **quoteCart**). Trước refactoring cần xác định thêm ca Gold sát ngưỡng 10.000 xu, trường hợp làm tròn, số âm, lượng không nguyên và tổng vượt giới hạn. Cần bảo vệ **ý nghĩa miễn phí vận chuyển dựa trên tổng trước giảm**, vì khi tách hàm có thể vô tình chuyển đầu vào sang tổng sau giảm.

Test hành vi không nên buộc chặt vào chi tiết **setDiscount** hoặc **toQuote**. Nếu test chỉ biết nhiều helper nội bộ, việc đổi cấu trúc sẽ khiến test vỡ dù hành vi đầu cuối vẫn đúng.

### 9.2. Phép đo cần chọn theo câu hỏi, không theo ngưỡng tùy tiện

| Dữ liệu quan sát | Giúp trả lời | Giới hạn |
| --- | --- | --- |
| Số dòng của hàm | Có vùng mã nào đủ dài để cần xem? | Giảm dòng có thể chỉ chuyển mã sang nơi khác |
| Độ phức tạp nhánh, độ lồng điều kiện | Đường đi quyết định có khó kiểm chứng không? | Tách hàm có thể làm số đo cục bộ thấp mà độ khó toàn luồng không đổi |
| Số helper và mức sâu chuỗi gọi | Người đọc cần đi qua bao nhiêu lớp để hiểu một yêu cầu? | Chuỗi gọi sâu có thể hợp lý nếu mỗi tầng che một trách nhiệm thật |
| Số lần chuyển file khi đọc một yêu cầu | Luồng bị trải ra nhiều nơi hay không? | Công cụ IDE và kinh nghiệm người đọc ảnh hưởng kết quả |
| Số trạng thái trung gian, phép gán lên context | Dữ liệu phụ thuộc thứ tự có được che giấu không? | Context là thực thể nghiệp vụ thật có thể hợp lý |
| Các file thường được sửa cùng nhau trong PR | Một lý do thay đổi có đang lan qua nhiều nơi không? | Commit lớn có thể gom nhiều lý do, cần đọc nội dung yêu cầu |
| Thời gian xử lý, review và lỗi hồi quy | Refactoring có giảm chi phí thực tế không? | Bị ảnh hưởng bởi độ khó yêu cầu, nhóm, quy trình và mức độ test |

Có thể đo **trước và sau** một thay đổi cùng loại, ví dụ “thay ngưỡng miễn phí vận chuyển”. Thử để một thành viên chưa quen mã trả lời: “Quy tắc này ở đâu, đầu vào là gì, có ảnh hưởng giảm giá không?” Quan sát số nơi phải mở và các hiểu nhầm, rồi dùng kết quả như **bằng chứng định tính**, không xem đây là phép đo chính xác tuyệt đối.

### 9.3. Một ví dụ chi phí giả định

Giả sử việc đổi quy tắc phí cần:

| Hoạt động | Sau chia cơ học | Sau khi làm rõ ranh giới |
| --- | ---: | ---: |
| Định vị nơi sở hữu chính sách | 50 phút | 15 phút |
| Hiểu dữ liệu và thứ tự phụ thuộc | 45 phút | 15 phút |
| Sửa và review mã | 40 phút | 30 phút |
| Kiểm thử hành vi liên quan | 45 phút | 40 phút |
| **Tổng** | **180 phút** | **100 phút** |

Đây là **số liệu minh họa**, không phải kết quả đo thực tế. Nó cho thấy chi phí không chỉ nằm ở việc viết code. Trước khi refactor, cần so sánh lợi ích kỳ vọng của những thay đổi tương lai với chi phí ban đầu, nguy cơ hồi quy và mức độ tự tin của test. Nếu khu vực mã ít thay đổi hoặc khó kiểm chứng, giữ nguyên và bổ sung test có thể tốt hơn.

## 10. Quy trình sửa một luồng đã bị phân mảnh

### Bước 1: Viết lại ý định của luồng bằng ngôn ngữ nghiệp vụ

Ví dụ: “Kiểm tra giỏ hợp lệ → tính tổng tiền hàng → áp chính sách giảm giá → tính phí vận chuyển → trả báo giá”. Nếu không thể viết được trình tự ở mức ý nghĩa này, cần hiểu hợp đồng trước khi chỉnh code.

### Bước 2: Vẽ luồng dữ liệu và tác dụng phụ

Ghi mỗi helper **đọc gì, ghi gì, trả gì**; helper nào chỉ chạy đúng sau helper khác. Đánh dấu điểm gọi API, ghi database, transaction, retry và các điều kiện lỗi. Đây là cách phát hiện temporal coupling ẩn trong context.

### Bước 3: Tìm ranh giới thực sự có lý do thay đổi

Phân biệt **quy tắc giảm giá** với **quy tắc vận chuyển**, và cả hai với **việc dựng một object kết quả**. Hai chính sách có thể thay đổi độc lập nên có lý do để trích. Một phép gán chỉ phục vụ dòng tiếp theo có thể nên ở lại cùng hàm.

### Bước 4: Chọn thao tác nhỏ nhất để làm rõ

- **Inline Function** khi helper không bổ sung ý nghĩa hoặc chỉ gây chuyển hướng.
- **Rename Method/Variable** khi ranh giới hợp lý nhưng tên không biểu đạt ý định.
- **Extract Function** khi có chính sách, bất biến, thuật toán hoặc điểm kiểm thử riêng.
- **Move Method/Extract Class** khi hành vi đang ở sai nơi sở hữu dữ liệu hoặc trách nhiệm.
- **Loại context chỉ dùng truyền biến tạm** nếu có thể thay bằng giá trị bất biến và kết quả trả về; giữ context nếu nó là mô hình nghiệp vụ có vòng đời thật.

### Bước 5: Refactor từng đoạn, giữ hành vi

Chốt trước kỳ vọng với test; đổi một nhóm nhỏ; chạy test. Kiểm tra cả lỗi, side effect, cách làm tròn, thời điểm và thứ tự thao tác. **Refactoring không tự bao gồm việc đổi điều kiện nghiệp vụ**, chẳng hạn đổi mức giảm Gold hoặc ngưỡng miễn phí vận chuyển.

### Bước 6: Đọc lại như người mới

Đọc từ hàm gọi chính và tự hỏi: “Tôi có biết luồng làm gì mà không cần mở hết helper không?”, “Muốn sửa chính sách A tôi phải hiểu những phần nào?”, “Phần nào vẫn đang phụ thuộc thứ tự ngầm?”. Nếu chưa cải thiện, xem lại ranh giới thay vì tiếp tục tách.

## 11. Liên hệ với các code smell khác

| Code smell | Quan hệ với chia hàm cơ học | Câu hỏi để tránh sửa máy móc |
| --- | --- | --- |
| **Long Method** | Là dấu hiệu khiến nhóm muốn trích xuất; trích xuất sai có thể làm luồng khó hơn | Những phần nào thực sự mang ý định hoặc trách nhiệm riêng? |
| **Large Class** | Các biến cục bộ bị chuyển thành field và helper bị dồn vào một class lớn | Class có đang chứa các bước tạm của một quy trình thay vì bảo vệ một bất biến rõ? |
| **Duplicate Code** | Khi helper khó dùng hoặc sai ngữ nghĩa, nhóm có thể sao chép logic sang nơi khác | Những bản sao có phải cùng quy tắc nghiệp vụ không? |
| **Feature Envy** | Di chuyển helper đến utility nhưng helper vẫn đọc rất sâu dữ liệu một đối tượng khác | Hành vi có thuộc về đối tượng sở hữu dữ liệu không? |
| **Shotgun Surgery** | Một quyết định bị bẻ thành nhiều helper ở nhiều file, khiến đổi một quy tắc phải sửa hàng loạt nơi | Có thể đưa nguồn quyết định về một ranh giới mà không gom sai các trách nhiệm khác không? |

Những smell này không tạo thành chuỗi nhân quả bắt buộc. Chia hàm cơ học **có thể** làm lộ hoặc tạo ra vấn đề mới, nhưng để kết luận cần kiểm tra tác động của **yêu cầu cụ thể** lên mã thực tế.

## 12. Bài tập nhận diện và lời giải gợi ý

### Bài tập 1: Một hàm dài hay chuỗi hàm rỗng ý nghĩa?

~~~ts
function printInvoice(invoice: Invoice): string {
  const text = initText();
  addHeader(text, invoice);
  addLines(text, invoice);
  addFooter(text, invoice);
  return text.value;
}
~~~

**Câu hỏi:** Đây có chắc là chia hàm cơ học không?

**Gợi ý:** Chưa thể kết luận. Nếu **addHeader**, **addLines**, **addFooter** đóng gói các phần của một tài liệu có quy tắc định dạng riêng, chúng là ranh giới có ý nghĩa. Nếu mỗi hàm chỉ nối một chuỗi rất ngắn, đều chia sẻ một context mutable và luôn phải sửa cùng nhau, việc đặt nội dung gần nhau hoặc dùng hàm trả chuỗi rõ ràng có thể dễ đọc hơn. Hãy kiểm tra cách tạo output, test và lịch sử thay đổi.

### Bài tập 2: Chỉ ra temporal coupling

~~~ts
type SummaryContext = {
  amount?: number;
  tax?: number;
  total?: number;
};

function setTax(ctx: SummaryContext): void {
  ctx.tax = ctx.amount! * 0.1;
}

function setTotal(ctx: SummaryContext): void {
  ctx.total = ctx.amount! + ctx.tax!;
}
~~~

**Câu hỏi:** Điều gì xảy ra khi gọi **setTotal** trước **setTax**? Có thể thay hợp đồng nào?

**Gợi ý:** **ctx.tax** chưa được gán có thể làm **total** thành **NaN**. Dấu **!** không kiểm tra runtime. Nếu đây chỉ là phép tính, hàm **calculateTax(amount)** trả số và hàm **calculateTotal(amount, tax)** nhận đầu vào rõ ràng giúp giảm phụ thuộc thứ tự. Cũng có thể gộp hai biểu thức trong một hàm khi không có lý do thay đổi độc lập.

### Bài tập 3: Có nên tách một biểu thức một dòng?

~~~ts
function hasFreeShipping(subtotalCents: number): boolean {
  return subtotalCents >= 10_000;
}
~~~

**Câu hỏi:** Hàm một dòng này có “quá nhỏ” không?

**Gợi ý:** Không tự động. Nó đặt tên cho chính sách có khả năng thay đổi và có thể được nhiều nơi sử dụng. Nếu mức miễn phí vận chuyển được quản lý ở đây và các bên dùng chung cùng chính sách, đây là ranh giới hợp lý. Nếu hàm chỉ che một phép so sánh cục bộ với một giá trị đã rõ trong ngữ cảnh, việc inline cũng có thể tốt. Cần xác minh **nguồn sở hữu chính sách** trước.

### Bài tập 4: Test nào bảo vệ việc trích xuất?

Một người refactor hàm báo giá bằng cách truyền **tổng tiền sau giảm** vào hàm tính phí vận chuyển, thay vì tổng tiền trước giảm.

**Gợi ý:** Test đơn hàng Gold có tổng hàng đúng **10.000 xu** sẽ bắt lỗi: theo yêu cầu, phí vận chuyển phải bằng **0**, dù sau giảm tiền hàng chỉ còn **9.000 xu**. Test đầu ra ở ranh giới nghiệp vụ hữu ích hơn test cứng vào số helper hoặc cách helper được gọi.

### Bài tập 5: Khi nào nên gộp lại?

Trong một phương thức xử lý dữ liệu, bốn helper **readValue**, **setTemp**, **setResult**, **copyResult** nằm ở bốn file, chỉ được gọi theo một chuỗi và không có nơi dùng khác.

**Gợi ý:** Hãy đo số nơi phải đọc để hiểu một thay đổi, liệt kê đầu vào/đầu ra và xác định xem mỗi helper có sở hữu quy tắc riêng không. Nếu chúng chỉ là các bước biểu thức của cùng một quyết định và việc gộp không làm mất ranh giới side effect hay bất biến, **Inline Function** rồi đặt lại tên cho biến/hàm chính có thể là cách sửa nhỏ nhất.

## 13. Ghi nhớ

**Một hàm ngắn không tự động dễ hiểu; nhiều hàm nhỏ không tự động tạo thiết kế tốt.** Chia hàm cơ học trở thành vấn đề khi việc trích xuất chỉ che cú pháp, khiến luồng dữ liệu và thứ tự thực thi khó quan sát, hoặc phân tán một trách nhiệm qua nhiều nơi.

Khi nhận diện Long Method, hãy xem xét **ý định, ranh giới trách nhiệm, dữ liệu, điều kiện lỗi, test và lịch sử thay đổi**. Giữ những bước cần hiểu chung ở gần nhau; trích những chính sách, thuật toán hoặc tác dụng phụ có hợp đồng thực sự rõ. Dùng **Inline Function, Rename, Extract Function, Move Method** hay kỹ thuật khác theo vấn đề đã kiểm chứng. Mục tiêu sau refactoring là **người đọc hiểu đường đi chính nhanh hơn và sửa đúng quy tắc an toàn hơn**, chứ không phải đạt một chỉ tiêu số dòng.
