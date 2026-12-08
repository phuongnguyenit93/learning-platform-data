# Kiểm thử các biến thể trước và sau khi hợp nhất mã

Nhìn thấy hai đoạn mã gần giống nhau, lập trình viên thường nghĩ đến **Extract Function**, tạo hàm dùng chung hoặc chuyển chúng vào một lớp tiện ích. Đó có thể là bước refactoring hợp lý, nhưng cũng có thể vô tình làm **hai quy tắc nghiệp vụ khác nhau** bị ràng buộc vào cùng một công thức. Khi một trong hai quy tắc thay đổi, lỗi lan sang luồng còn lại dù trước đó hai luồng hoạt động độc lập.

Vấn đề trọng tâm của **Duplicate Code (mã trùng lặp)** không chỉ là số dòng giống nhau. Cần xác định **phần tri thức nào thực sự chung**, **biến thể nào là khác biệt có chủ đích**, và **hợp nhất bằng cách nào để giữ đúng hành vi của từng biến thể**. Kiểm thử trước và sau khi hợp nhất là công cụ để trả lời các câu hỏi đó bằng bằng chứng, thay vì phỏng đoán từ hình thức mã.

Trong chương **Mã trùng lặp** của module Code Smell, bài này tập trung vào phương pháp kiểm thử các biến thể: lập bản đồ hành vi, thiết kế trường hợp phân biệt, ghi nhận hành vi cũ, kiểm tra kết quả sau refactor, xác minh khác biệt giữa các biến thể và xử lý những tác dụng phụ hoặc hợp đồng tích hợp. Kết quả mong muốn là giảm chi phí bảo trì **mà không xóa nhầm ranh giới trách nhiệm**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mã giống nhau về cú pháp** với **quy tắc thật sự có chung chủ sở hữu**.
2. Tạo ma trận kiểm thử bảo vệ **phần chung**, **nhánh đặc thù**, **trường hợp biên** và **ưu tiên lỗi** của từng biến thể.
3. Kết hợp **characterization test**, test theo đặc tả độc lập và **differential test** trước–sau để phát hiện hồi quy.
4. Thiết kế phần hợp nhất không đánh mất những khác biệt có ý nghĩa; tránh một hàm dùng chung với quá nhiều cờ điều khiển.
5. Kiểm tra kết quả trả về, ngoại lệ, thứ tự tác dụng phụ, tương thích API và rủi ro tính toán trước khi loại bỏ mã cũ.

## 1. Trước khi hợp nhất, phải biết đang trùng cái gì

Hai đoạn mã giống nhau về câu lệnh chưa chứng minh chúng nên có một nguồn triển khai. Có ít nhất ba dạng cần phân biệt.

| Dạng quan sát | Ví dụ | Hướng chẩn đoán |
| --- | --- | --- |
| **Cùng cơ chế tính toán** | Cả kênh WEB và PARTNER đều chia quãng đường thành các bậc và tính phụ phí khối lượng như nhau. | Có thể trích xuất **cơ chế chung**, giữ các chính sách còn lại riêng. |
| **Cùng một quy tắc nghiệp vụ** | Ba luồng đều định nghĩa một hạn mức hoàn tiền đã được xác nhận là duy nhất. | Nên tìm **chủ sở hữu quy tắc**, tránh ba bản sao có thể lệch nhau. |
| **Giống nhau tình cờ** | Chương trình tích điểm và chương trình khuyến mãi cùng dùng mốc 14 ngày, nhưng do hai nhóm độc lập quản lý. | Chưa chắc nên hợp nhất; cần kiểm tra lý do thay đổi. |

Giả sử hai hàm cùng chứa **if (days <= 14)**. Nếu một hàm áp dụng thời hạn trả hàng còn hàm kia áp dụng thời gian dùng thử, việc tạo **isWithinFourteenDays** dùng chung có thể tiết kiệm vài dòng hôm nay nhưng ép hai chính sách đổi cùng nhau về sau. Trùng *cú pháp* không nhất thiết trùng *tri thức*.

Ngược lại, nếu hai luồng tự thực hiện cùng một công thức phí vận chuyển đã được thống nhất, việc duy trì hai bản sao làm tăng nguy cơ mỗi lần sửa quy tắc phải cập nhật nhiều nơi. Khi đó kiểm thử giúp xác định ranh giới trích xuất.

### 1.1. Câu hỏi cần trả lời khi review

- Hai biến thể có **đặc tả chung** nào, và đặc tả đó do ai sở hữu?
- Điều kiện và kết quả nào **bắt buộc giống nhau**?
- Điều kiện nào **được phép khác nhau** vì kênh, hợp đồng hoặc phiên bản?
- Những thay đổi trong lịch sử có buộc hai nơi cập nhật đồng bộ không?
- Nếu chỉ sửa một biến thể, biến thể kia có nên thay đổi theo không?
- Khi trích xuất phần chung, các test có thể chứng minh cả **điểm giống** lẫn **điểm khác** không?

Đặt câu hỏi trước giúp tránh tình huống “refactor xong, test xanh” nhưng test chỉ kiểm tra đường thành công thông thường và bỏ qua những ngoại lệ chính sách.

## 2. Ca thực hành: hai biến thể tính phí giao hàng

Giả sử một nền tảng bán hàng có hai kênh báo giá giao hàng: **WEB** và **PARTNER**. Hai kênh chia sẻ quy tắc về quãng đường và khối lượng nhưng có chính sách phụ phí giao nhanh và chiết khấu khách GOLD khác nhau.

Các giá trị dưới đây chỉ là **giả định để minh họa kỹ thuật kiểm thử**, không phải biểu phí thực tế.

### 2.1. Hợp đồng của phần chung

Cả hai kênh nhận yêu cầu:

- **distanceKm**: quãng đường từ 0 đến 1.000 km, là số hữu hạn.
- **weightKg**: khối lượng lớn hơn 0 và không quá 100 kg, là số hữu hạn.
- **express**: có sử dụng dịch vụ nhanh không.
- **tier**: STANDARD hoặc GOLD.

Phí vận chuyển nền (đơn vị **VND nguyên**) được định nghĩa:

\[
B(d,w) = 18\,500
+ 3\,300 \cdot \max(0,\lceil d \rceil-3)
+ 2\,751 \cdot \max(0,\lceil w \rceil-1)
\]

Trong đó **d** là số km, **w** là khối lượng kg. Phần phí 2.751 VND cho một bậc khối lượng được chọn có chủ đích để các test có thể phát hiện **khác biệt làm tròn đến từng VND**. Giá trị biên rất quan trọng: đúng 3 km chưa phát sinh bậc quãng đường mới, còn 3,01 km thì có.

### 2.2. Những khác biệt phải giữ

| Chính sách | Kênh WEB | Kênh PARTNER |
| --- | --- | --- |
| Phí nền theo khoảng cách và khối lượng | Cùng công thức **B(d,w)** | Cùng công thức **B(d,w)** |
| Phụ phí express | **11.250 VND** | **15.000 VND** |
| Khách STANDARD | Không giảm phí | Không giảm phí |
| Khách GOLD | Giữ **90%** phí sau phụ phí, làm tròn **xuống** VND | Giữ **95%** phí sau phụ phí, làm tròn **gần nhất** VND |
| Đầu vào không hợp lệ | Ném **RangeError** với mã **INVALID_QUOTE_INPUT** | Cùng hợp đồng đầu vào |

**Mục tiêu hợp nhất:** chỉ đưa **công thức phí nền** về một nơi. Không hợp nhất nhầm phụ phí, tỷ lệ giảm và chế độ làm tròn vì đó là **chính sách riêng có chủ đích** của từng kênh.

### 2.3. Định nghĩa đầu vào và xác thực

~~~typescript
type CustomerTier = "STANDARD" | "GOLD";

type QuoteInput = Readonly<{
  distanceKm: number;
  weightKg: number;
  express: boolean;
  tier: CustomerTier;
}>;

function assertValidQuoteInput(input: QuoteInput): void {
  if (
    !Number.isFinite(input.distanceKm) ||
    input.distanceKm < 0 ||
    input.distanceKm > 1_000 ||
    !Number.isFinite(input.weightKg) ||
    input.weightKg <= 0 ||
    input.weightKg > 100 ||
    typeof input.express !== "boolean" ||
    (input.tier !== "STANDARD" && input.tier !== "GOLD")
  ) {
    throw new RangeError("INVALID_QUOTE_INPUT");
  }
}
~~~

Các hàm báo giá trong ví dụ trả về **number là VND nguyên**. Giới hạn đầu vào giữ các phép nhân ở phạm vi số an toàn. Trong hệ thống tiền tệ thật, cần áp dụng kiểu tiền và quy tắc làm tròn theo chính sách sản phẩm; ví dụ này cố ý dùng phép nhân số nguyên rồi chia để làm rõ vị trí làm tròn.

Hàm xác thực được giả định là thành phần dùng chung **đã tồn tại** trước khi thực hiện refactor phí nền. Nếu thực tế các kênh có quy tắc nhận đầu vào khác nhau, phải chẩn đoán và kiểm thử riêng, không ép chúng thống nhất chỉ vì hai đoạn validation trông giống nhau.

## 3. Trước refactoring: hai hàm tương tự nhưng không giống hệt

Phiên bản cũ của WEB:

~~~typescript
function quoteWebBefore(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const extraDistanceBands = Math.max(
    0,
    Math.ceil(input.distanceKm) - 3
  );
  const extraWeightBands = Math.max(
    0,
    Math.ceil(input.weightKg) - 1
  );

  const base = 18_500 +
    extraDistanceBands * 3_300 +
    extraWeightBands * 2_751;

  const withExpress = base + (input.express ? 11_250 : 0);

  if (input.tier === "GOLD") {
    return Math.floor(withExpress * 90 / 100);
  }

  return withExpress;
}
~~~

Phiên bản cũ của PARTNER:

~~~typescript
function quotePartnerBefore(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const extraDistanceBands = Math.max(
    0,
    Math.ceil(input.distanceKm) - 3
  );
  const extraWeightBands = Math.max(
    0,
    Math.ceil(input.weightKg) - 1
  );

  const base = 18_500 +
    extraDistanceBands * 3_300 +
    extraWeightBands * 2_751;

  const withExpress = base + (input.express ? 15_000 : 0);

  if (input.tier === "GOLD") {
    return Math.round(withExpress * 95 / 100);
  }

  return withExpress;
}
~~~

**Phần được lặp:** cách chia bậc km và kg, các hệ số, phép cộng phí nền. **Phần khác có chủ đích:** phụ phí express, tỷ lệ ưu đãi và cách làm tròn. Hai hàm có thể cho cùng kết quả trong vài trường hợp, nhưng đó không phải lý do để ép toàn bộ phần sau thành một nhánh chung.

Nếu người sửa nhìn thấy hơn mười dòng giống nhau và chỉ tạo một hàm **quoteShipping(input, isPartner)** chứa nhiều điều kiện, thiết kế mới có thể giảm số dòng nhưng làm chính sách của hai kênh phụ thuộc lẫn nhau. Điều quan trọng hơn là **trích xuất đúng đơn vị tri thức chung**.

## 4. Lập ma trận biến thể trước khi thay đổi mã

Ma trận nên có hai chiều:

1. **Biến thể nghiệp vụ:** WEB, PARTNER.
2. **Vùng đầu vào/hành vi:** dưới ngưỡng, đúng ngưỡng, vừa vượt ngưỡng, express, GOLD, giá trị không hợp lệ, trường hợp làm tròn.

Không cần thử mọi số thực trong miền; cần chọn những giá trị **phân biệt được các nhánh quan trọng** và các khác biệt được phép tồn tại.

### 4.1. Những trường hợp mẫu có kết quả độc lập

| ID | Quãng đường | Kg | Express | Tier | WEB mong đợi | PARTNER mong đợi | Mục đích |
| --- | ---: | ---: | --- | --- | ---: | ---: | --- |
| A | 3 | 1 | Không | STANDARD | 18.500 | 18.500 | Phí nền tại ngưỡng, hai kênh bằng nhau. |
| B | 3,01 | 1 | Không | STANDARD | 21.800 | 21.800 | Vừa vượt bậc quãng đường. |
| C | 3 | 1,01 | Không | STANDARD | 21.251 | 21.251 | Vừa vượt bậc khối lượng. |
| D | 3,01 | 1,01 | Có | STANDARD | 35.801 | 39.551 | Bảo vệ phụ phí express khác nhau. |
| E | 3,01 | 1,01 | Có | GOLD | 32.220 | 37.573 | Bảo vệ tỷ lệ và quy tắc làm tròn. |

Cách tính trường hợp D:

\[
B(3{,}01, 1{,}01) = 18\,500 + 3\,300 + 2\,751 = 24\,551
\]

Với kênh WEB: **24.551 + 11.250 = 35.801 VND**. Với PARTNER: **24.551 + 15.000 = 39.551 VND**.

Trường hợp E: WEB lấy **floor(35.801 × 90 / 100) = 32.220**, PARTNER lấy **round(39.551 × 95 / 100) = 37.573**. Nếu sau hợp nhất cả hai kênh dùng chung tỷ lệ hoặc cùng chế độ làm tròn, ít nhất trường hợp này sẽ phát hiện sai lệch.

Các kết quả **mong đợi** phải được tính từ **đặc tả đã xác nhận** hoặc một nguồn độc lập với code đang sửa. Không nên để test tự gọi hàm mới tạo ra giá trị expected, vì khi hàm mới sai, expected cũng sai theo.

### 4.2. Tập dữ liệu đầu vào lỗi

Ngoài các giá trị hợp lệ, cần kiểm tra ít nhất:

| Trường hợp | Ví dụ | Hợp đồng cần giữ |
| --- | --- | --- |
| Quãng đường âm | **-0,1 km** | Ném RangeError. |
| Quãng đường không hữu hạn | **NaN**, **Infinity** | Ném RangeError. |
| Quãng đường vượt giới hạn | **1.001 km** | Ném RangeError. |
| Khối lượng bằng 0/âm | **0 kg**, **-1 kg** | Ném RangeError. |
| Khối lượng quá giới hạn | **100,1 kg** | Ném RangeError. |
| Kiểu flag sai ở dữ liệu runtime | **express = "true"** | Phải bị chặn tại ranh giới xác thực. |
| Tier lạ ở dữ liệu runtime | **"VIP"** | Phải bị chặn tại ranh giới xác thực. |

Trong code TypeScript đã kiểm tra kiểu, các trường string sai sẽ bị compiler ngăn. Nhưng dữ liệu JSON hoặc giá trị bị ép kiểu có thể vẫn tới runtime; test tại adapter cần kiểm tra chúng. Không dùng **as QuoteInput** như một cách thay thế xác thực dữ liệu ngoài.

## 5. Ba lớp test bổ trợ nhau, không thay thế nhau

### 5.1. Test theo đặc tả độc lập

Với mỗi biến thể, viết expected theo bảng yêu cầu, do người kiểm thử hoặc người sở hữu nghiệp vụ kiểm tra. Các test này trả lời: **“Mỗi kênh có làm đúng điều cần làm không?”**

Đây là lớp bảo vệ quan trọng nhất chống việc **giữ nguyên một bug cũ** khi hợp nhất. Nếu đoạn mã cũ đang tính sai mốc 3 km, việc so sánh hàm mới với hàm cũ chỉ khiến cả hai cùng sai.

### 5.2. Characterization test cho mã kế thừa

Khi hệ thống cũ thiếu tài liệu, test ghi nhận **hành vi hiện tại** tại những đầu vào đại diện. Nó giúp phát hiện khi refactor vô tình thay đổi hành vi, kể cả hành vi kỳ lạ chưa được giải thích.

Nhưng cần ghi rõ nhãn: **“hành vi hiện tại” không đồng nghĩa “hành vi đúng nghiệp vụ”**. Nếu characterization test ghi nhận việc trả phí 0 cho mã phương thức không hợp lệ, không nên mặc định biến đó thành yêu cầu vĩnh viễn. Hãy xác minh và xử lý như một bug fix riêng nếu thực sự sai.

### 5.3. Differential test trước–sau

Chạy cùng một tập đầu vào qua **phiên bản cũ** và **phiên bản mới**, so sánh kết quả cho **cùng một biến thể**:

~~~text
WEB trước  ──┐
             ├── cùng input ──> so sánh output, lỗi, tác dụng phụ
WEB sau   ──┘

PARTNER trước ─┐
               ├── cùng input ──> so sánh output, lỗi, tác dụng phụ
PARTNER sau  ──┘
~~~

Không nên lấy **WEB sau** so với **PARTNER sau** rồi yêu cầu chúng bằng nhau. Những khác biệt về phụ phí và chiết khấu đã được xác nhận phải được giữ lại. Differential test hữu ích để phát hiện hồi quy, nhưng **chỉ chứng minh sự tương đương với mã cũ trên những trường hợp đã thử**, không chứng minh mã cũ đúng ở mọi đầu vào.

| Lớp test | Bảo vệ điều gì? | Rủi ro nếu chỉ dùng một mình |
| --- | --- | --- |
| **Đặc tả độc lập** | Quy tắc đúng theo yêu cầu đã xác nhận. | Có thể bỏ sót hành vi phụ hoặc trường hợp hiếm của mã cũ. |
| **Characterization** | Hành vi đang tồn tại, kể cả hành vi bất ngờ. | Có thể khóa chặt bug cũ. |
| **Differential** | Tính tương đương trước–sau trên tập đầu vào được thử. | Hai phiên bản có thể cùng sai hoặc cùng bỏ sót một nhánh. |

Bộ test tốt dùng **cả ba góc nhìn**, có trọng tâm theo độ rủi ro của chức năng.

## 6. Refactoring: trích xuất cơ chế chung, giữ chính sách riêng

Sau khi đã ghi nhận các biến thể và có test bảo vệ, trích xuất riêng **phí nền**:

~~~typescript
function deliveryBaseFeeVnd(input: QuoteInput): number {
  const extraDistanceBands = Math.max(
    0,
    Math.ceil(input.distanceKm) - 3
  );
  const extraWeightBands = Math.max(
    0,
    Math.ceil(input.weightKg) - 1
  );

  return 18_500 +
    extraDistanceBands * 3_300 +
    extraWeightBands * 2_751;
}

function quoteWebAfter(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const withExpress = deliveryBaseFeeVnd(input) +
    (input.express ? 11_250 : 0);

  if (input.tier === "GOLD") {
    return Math.floor(withExpress * 90 / 100);
  }

  return withExpress;
}

function quotePartnerAfter(input: QuoteInput): number {
  assertValidQuoteInput(input);

  const withExpress = deliveryBaseFeeVnd(input) +
    (input.express ? 15_000 : 0);

  if (input.tier === "GOLD") {
    return Math.round(withExpress * 95 / 100);
  }

  return withExpress;
}
~~~

**Tại sao không đưa cả hai chính sách vào một hàm?** Vì bài toán đã xác nhận chỉ **công thức phí nền** cần thay đổi cùng nhau. Phụ phí và chiết khấu có chủ sở hữu hoặc chu kỳ thay đổi riêng. Hai hàm sau vẫn có vài dòng tương tự, và điều đó **có thể đúng thiết kế**.

**Tại sao vẫn gọi assertValidQuoteInput ở từng kênh?** Vì đây là bề mặt được gọi trực tiếp; cùng hợp đồng đầu vào cần được bảo vệ. Hàm trích xuất **deliveryBaseFeeVnd** giả định nhận đầu vào đã kiểm chứng. Nếu nhiều nơi gọi trực tiếp phần chung, cần làm rõ tiền điều kiện hoặc cung cấp API an toàn hơn thay vì dựa vào lời hứa ngầm.

### 6.1. Ranh giới chung và riêng sau hợp nhất

~~~mermaid
flowchart TD
  W["quoteWebAfter"] --> V["assertValidQuoteInput"]
  P["quotePartnerAfter"] --> V
  W --> B["deliveryBaseFeeVnd: cơ chế chung"]
  P --> B
  W --> WC["WEB: express 11.250; GOLD 90%, floor"]
  P --> PC["PARTNER: express 15.000; GOLD 95%, round"]
~~~

Sơ đồ nhấn mạnh: **dùng chung phần có cùng lý do thay đổi**, không ép phần khác biệt thành một tập cờ khó hiểu. Nếu sau này sản phẩm xác nhận thêm một chính sách thực sự chung, có thể tiếp tục trích xuất với test tương ứng.

### 6.2. Refactoring giữ hành vi không phải lúc nào cũng giảm tất cả đoạn tương tự

Một mục tiêu đo được của lần sửa này là từ hai công thức tính phí nền có thể lệch thành **một công thức sở hữu chung**, trong khi hai kênh vẫn có các công thức chiết khấu riêng đúng hợp đồng.

Nếu reviewer chỉ nhìn tỷ lệ mã giống nhau còn lại và yêu cầu hợp nhất tiếp, hãy hỏi liệu phần còn lại **có còn chung lý do thay đổi không**. Không nên biến quy tắc ưu đãi độc lập thành phụ thuộc chung chỉ để giảm dòng code.

## 7. Kiểm thử có thể tái sử dụng cho mọi biến thể

Thay vì viết toàn bộ test cho WEB rồi sao chép một bản khác cho PARTNER, ta có thể chia sẻ **cấu trúc kiểm thử** nhưng giữ **expected riêng từng kênh**.

### 7.1. Bảng fixture có nhãn rõ ràng

~~~typescript
type Channel = "WEB" | "PARTNER";

type QuoteFixture = {
  name: string;
  input: QuoteInput;
  expected: Record<Channel, number>;
};

const quoteFixtures: QuoteFixture[] = [
  {
    name: "at the base thresholds",
    input: {
      distanceKm: 3,
      weightKg: 1,
      express: false,
      tier: "STANDARD"
    },
    expected: { WEB: 18_500, PARTNER: 18_500 }
  },
  {
    name: "just above the distance threshold",
    input: {
      distanceKm: 3.01,
      weightKg: 1,
      express: false,
      tier: "STANDARD"
    },
    expected: { WEB: 21_800, PARTNER: 21_800 }
  },
  {
    name: "just above the weight threshold",
    input: {
      distanceKm: 3,
      weightKg: 1.01,
      express: false,
      tier: "STANDARD"
    },
    expected: { WEB: 21_251, PARTNER: 21_251 }
  },
  {
    name: "express, standard customer",
    input: {
      distanceKm: 3.01,
      weightKg: 1.01,
      express: true,
      tier: "STANDARD"
    },
    expected: { WEB: 35_801, PARTNER: 39_551 }
  },
  {
    name: "express, gold customer",
    input: {
      distanceKm: 3.01,
      weightKg: 1.01,
      express: true,
      tier: "GOLD"
    },
    expected: { WEB: 32_220, PARTNER: 37_573 }
  }
];
~~~

Test fixtures phải được rà soát theo đặc tả. Những con số expected được ghi độc lập; không gọi **deliveryBaseFeeVnd** ngay trong phần expected vì sẽ khiến cùng bug có thể đi vào cả mã kiểm thử.

### 7.2. Chạy cùng bộ fixture cho before và after

~~~typescript
type QuoteFunction = (input: QuoteInput) => number;

type Implementation = {
  channel: Channel;
  before: QuoteFunction;
  after: QuoteFunction;
};

const implementations: Implementation[] = [
  {
    channel: "WEB",
    before: quoteWebBefore,
    after: quoteWebAfter
  },
  {
    channel: "PARTNER",
    before: quotePartnerBefore,
    after: quotePartnerAfter
  }
];

for (const impl of implementations) {
  describe(impl.channel + " delivery quote", () => {
    for (const fixture of quoteFixtures) {
      it(fixture.name, () => {
        const expected = fixture.expected[impl.channel];
        const oldValue = impl.before(fixture.input);
        const newValue = impl.after(fixture.input);

        // Hai phiên bản đều phải đúng theo đặc tả.
        expect(oldValue).toBe(expected);
        expect(newValue).toBe(expected);

        // Đồng thời, refactor không đổi đầu ra của biến thể.
        expect(newValue).toBe(oldValue);
      });
    }
  });
}
~~~

Đây là cú pháp kiểm thử minh họa theo phong cách Jest/Vitest; giả sử các hàm ở phần trước đã được khai báo trong cùng phạm vi hoặc import đúng cách.

Có **ba phép so sánh** với ý nghĩa khác nhau: before–expected phát hiện sai của mã cũ; after–expected bảo vệ nghiệp vụ; after–before phát hiện hồi quy do refactoring. Trong hệ thống kế thừa, nếu before không khớp đặc tả, cần **xử lý và ghi nhận sai lệch** trước khi coi phép so sánh cũ–mới là yêu cầu bắt buộc.

### 7.3. Test riêng điều bắt buộc phải khác

Một tập test chỉ xác nhận từng kênh đúng expected có thể đã đủ. Nhưng với yêu cầu “giữ khác biệt giữa biến thể”, một test nêu **ý nghĩa chênh lệch** giúp reviewer nhận ra lỗi gộp chính sách:

~~~typescript
it("keeps channel-specific express and GOLD policies", () => {
  const input: QuoteInput = {
    distanceKm: 3.01,
    weightKg: 1.01,
    express: true,
    tier: "GOLD"
  };

  expect(quoteWebAfter(input)).toBe(32_220);
  expect(quotePartnerAfter(input)).toBe(37_573);
  expect(quoteWebAfter(input))
    .not.toBe(quotePartnerAfter(input));
});
~~~

Không nên dùng **expect(web).not.toBe(partner)** cho **mọi đầu vào**: ở trường hợp A, hai kênh có chủ đích trả cùng 18.500 VND. Sự khác biệt chỉ là yêu cầu với các tình huống đã được xác nhận khác chính sách.

## 8. Kiểm thử đầu vào sai và kiểu lỗi

Đoạn mã gốc và mã mới cùng gọi **assertValidQuoteInput**. Dù phần validation không được trích xuất trong lần sửa, vẫn nên bảo vệ để phát hiện việc vô tình bỏ kiểm tra hoặc đổi thứ tự áp dụng.

~~~typescript
const validInput: QuoteInput = {
  distanceKm: 3,
  weightKg: 1,
  express: false,
  tier: "STANDARD"
};

const invalidInputs: QuoteInput[] = [
  { ...validInput, distanceKm: -0.1 },
  { ...validInput, distanceKm: Number.NaN },
  { ...validInput, distanceKm: Number.POSITIVE_INFINITY },
  { ...validInput, distanceKm: 1_001 },
  { ...validInput, weightKg: 0 },
  { ...validInput, weightKg: -1 },
  { ...validInput, weightKg: 100.1 }
];

for (const impl of implementations) {
  for (const input of invalidInputs) {
    it(impl.channel + " rejects invalid input", () => {
      expect(() => impl.before(input)).toThrow(RangeError);
      expect(() => impl.after(input)).toThrow(RangeError);
    });
  }
}
~~~

Nếu thông điệp **INVALID_QUOTE_INPUT** hoặc mã lỗi là hợp đồng của caller, cần kiểm tra cả giá trị đó. Không nên chỉ xác nhận “có ném lỗi” vì **TypeError** do truy cập thuộc tính null khác với **RangeError** do validation có chủ đích. Với dữ liệu chưa đáng tin, bộ parse HTTP/JSON còn phải bảo vệ cả trường thiếu, sai kiểu và cấu trúc không phải object.

Cũng cần chú ý **thứ tự lỗi** nếu nhiều điều kiện cùng không hợp lệ: trước khi đổi logic, phải biết caller mong nhận lỗi nào đầu tiên hoặc danh sách tất cả lỗi. Đổi một hàm trả kết quả lỗi thành ném ngoại lệ cũng là thay đổi hợp đồng, không chỉ là đổi cách tổ chức code.

## 9. Kiểm tra thêm những giá trị biên và quan hệ bất biến

Một bộ fixture năm dòng là khởi đầu tốt nhưng chưa đủ bảo vệ toàn bộ miền giá trị. Hãy bổ sung kiểm thử theo **phân vùng tương đương**, **biên** và **thuộc tính bất biến**.

### 9.1. Phân vùng tương đương theo bậc

Với công thức **ceil**, các giá trị trong cùng một bậc có kết quả giống nhau nếu các điều kiện khác giữ nguyên. Ví dụ:

- Quãng đường **3,01 km** và **3,99 km** đều thuộc bậc vượt ngưỡng thứ nhất.
- Khối lượng **1,01 kg** và **1,99 kg** đều thuộc bậc bổ sung thứ nhất.
- Quãng đường đúng **3 km** khác **3,01 km**.
- Khối lượng đúng **1 kg** khác **1,01 kg**.

Đó là những quan hệ test hữu ích vì chúng bắt được lỗi **floor thay ceil**, **> thay >=**, hoặc cộng sai một bậc trong phần chung.

### 9.2. Thuộc tính khi giữ cùng chính sách

Với các đầu vào hợp lệ và cùng **tier**, **express**:

- Phí báo giá theo từng kênh **không được giảm** khi quãng đường hoặc khối lượng tăng (theo công thức giả định).
- Phí GOLD **không lớn hơn** phí STANDARD của cùng kênh và đầu vào còn lại.
- Bật express **không làm phí giảm**.
- Kết quả luôn là **số nguyên VND không âm** trong phạm vi hợp lệ.
- Với cùng input, phiên bản trước và sau của **cùng kênh** phải cho kết quả bằng nhau.

Đây là các thuộc tính xuất phát từ đặc tả ví dụ; với sản phẩm thực có gói miễn phí, mức giá trần hoặc ưu đãi phức tạp, một số quan hệ có thể không còn đúng. Không lấy property-based test làm chứng cứ độc lập nếu bản thân thuộc tính chưa được xác nhận.

### 9.3. Ví dụ test theo quan hệ cùng bậc

~~~typescript
it("uses the same distance band for 3.01 and 3.99 km", () => {
  const base: QuoteInput = {
    distanceKm: 3.01,
    weightKg: 1,
    express: false,
    tier: "STANDARD"
  };

  expect(quoteWebAfter(base)).toBe(
    quoteWebAfter({ ...base, distanceKm: 3.99 })
  );
});

it("increases the base fee just above 3 km", () => {
  const base: QuoteInput = {
    distanceKm: 3,
    weightKg: 1,
    express: false,
    tier: "STANDARD"
  };

  expect(quoteWebAfter({ ...base, distanceKm: 3.01 }))
    .toBe(quoteWebAfter(base) + 3_300);
});
~~~

Để tăng độ bao phủ, có thể sinh nhiều đầu vào hợp lệ một cách tái lập với seed cố định rồi chạy differential test. Khi có thất bại, ghi lại **seed và input nhỏ nhất gây lỗi**. Nhưng một nghìn test ngẫu nhiên không thay thế test có chủ đích ở đúng biên 3 km, 1 kg hoặc khác biệt làm tròn.

## 10. Vì sao kiểm thử “trước = sau” có thể đánh lừa?

### 10.1. Mã cũ và mã mới cùng sai

Giả sử mã cũ tính phí bậc bằng **Math.floor(distanceKm)** thay cho **Math.ceil(distanceKm)**, mã mới chỉ trích xuất nguyên công thức đó. Differential test sẽ xanh vì hai phiên bản cùng trả sai ở **3,01 km**. Vì vậy phải có **expected độc lập theo yêu cầu**.

### 10.2. Test chỉ dùng giá trị khiến biến thể giống nhau

Nếu chỉ test khách STANDARD, không express, ở ngưỡng nền, cả hai kênh đều trả 18.500 VND. Một refactor vô tình xóa chính sách PARTNER có thể không bị phát hiện.

Cần chọn dữ liệu **phân biệt**: express cho phụ phí, GOLD cho giảm giá, giá tạo ra phần thập phân khi áp dụng phần trăm cho làm tròn. Trong ví dụ này, trường hợp **E** bảo vệ chính xác những khác biệt đó.

### 10.3. Test dùng cùng công thức để tự tạo expected

~~~typescript
// Tránh cách tính expected từ chính implementation đang kiểm tra.
const expected = deliveryBaseFeeVnd(input) +
  (input.express ? 11_250 : 0);
~~~

Nếu deliveryBaseFeeVnd sai, expected có thể sai theo. Thay vào đó, dùng bảng ví dụ nghiệp vụ đã tính tay hoặc bộ oracle độc lập được kiểm tra. Có thể tái sử dụng **cấu trúc chạy test**, nhưng phải thận trọng với **logic tạo kết quả mong đợi**.

### 10.4. Chỉ so đầu ra, bỏ qua tác dụng phụ

Hai phương thức có thể trả cùng số tiền nhưng khác trình tự **ghi audit**, **đặt trạng thái**, **gửi sự kiện** hoặc **gọi cổng thanh toán**. Nếu hợp nhất mã có I/O, so sánh một số trả về là chưa đủ.

### 10.5. So snapshot quá rộng mà không hiểu hợp đồng

Golden master hoặc snapshot hữu ích khi cần ghi nhận đầu ra lớn, nhưng snapshot có thể chứa trường động, thứ tự không đáng kể, ID ngẫu nhiên hoặc dữ liệu nhạy cảm. Cần cố định hoặc chuẩn hóa những phần không thuộc hợp đồng, rồi review thay đổi snapshot một cách có ý nghĩa; không cập nhật snapshot hàng loạt chỉ để test xanh.

## 11. Biến thể có tác dụng phụ phải kiểm thử cả trình tự

Ví dụ cùng một luồng xác nhận đơn, nhưng kênh WEB và PARTNER có thể khác về điểm phát sự kiện, mức retry hoặc cách thông báo. Nếu trích xuất phần chung mà vô tình di chuyển một thao tác, số lượng sự kiện, giao dịch và thứ tự thực thi có thể đổi.

Hãy lập bảng **đường đi quan sát được**:

| Tình huống | Điều cần quan sát | Ví dụ kiểm thử |
| --- | --- | --- |
| Thành công | Thứ tự đọc dữ liệu, ghi nhận, phát sự kiện theo hợp đồng. | Spy/mock ghi lại chuỗi lời gọi có ý nghĩa. |
| Đầu vào không hợp lệ | Không có thao tác ghi tiền hoặc xuất hàng. | Xác nhận gateway không được gọi. |
| Hệ thống ngoài lỗi | Lỗi được ánh xạ và xử lý bù phù hợp. | Integration test với lỗi giả lập. |
| Gọi lại cùng yêu cầu | Không tạo thao tác tiền/đặt hàng trùng nếu hợp đồng yêu cầu idempotency. | Test lặp request với cùng idempotency key. |
| Hai yêu cầu đồng thời | Không phá bất biến tồn kho hoặc thanh toán. | Test tích hợp/giao dịch tại lớp sở hữu dữ liệu. |

Một test có thể ghi nhận **thứ tự những tác dụng phụ quan trọng**, nhưng không nên khóa mọi lời gọi nội bộ không phải hợp đồng. Nếu sau khi Extract Function, đường gọi helper thay đổi mà kết quả và side effect quan sát được vẫn đúng, test nên tiếp tục xanh.

### 11.1. Ví dụ ghi nhận thứ tự tác dụng phụ

~~~typescript
type EventSink = {
  record: (event: string) => void;
};

function processAcceptedOrder(
  sink: EventSink,
  orderId: string
): void {
  sink.record("validated:" + orderId);
  sink.record("reserved:" + orderId);
  sink.record("confirmed:" + orderId);
}

it("preserves the required event order", () => {
  const events: string[] = [];
  processAcceptedOrder(
    { record: event => events.push(event) },
    "order-1"
  );

  expect(events).toEqual([
    "validated:order-1",
    "reserved:order-1",
    "confirmed:order-1"
  ]);
});
~~~

Đây chỉ là ví dụ cách test chuỗi sự kiện có thể quan sát, không phải quy trình xử lý đơn có giao dịch thật. Trong hệ thống thật, không nên suy từ một test mảng sự kiện rằng các lời gọi mạng đã được cam kết bền vững; cần kiểm thử tầng tích hợp và cơ chế lưu/khôi phục lỗi.

## 12. Giữ nguyên hợp đồng API và dữ liệu trong quá trình hợp nhất

Khi đoạn mã trùng nằm ở nhiều lớp, refactor có thể ảnh hưởng bề mặt công khai dù ta chỉ định “gom helper”. Cần kiểm tra:

- **Kiểu và cấu trúc kết quả:** số nguyên VND, object lỗi, null hay undefined.
- **Đơn vị:** cent, VND, mili giây, giây, ngày lịch.
- **Ngoại lệ và mã lỗi:** loại lỗi, thông điệp ổn định, mức ưu tiên khi nhiều điều kiện sai.
- **Thứ tự xử lý:** round trước hay sau giảm giá; thuế trước hay sau chiết khấu; log trước hay sau xác thực.
- **Serialization:** tên trường DTO/JSON, kiểu dữ liệu, giá trị mặc định, thứ tự nếu hợp đồng yêu cầu.
- **Tính tương thích:** caller bên ngoài có thể vẫn dùng API cũ, đặc biệt với thư viện hoặc dịch vụ có version.

Phần chung nên được đặt ở **nơi sở hữu** hợp lý. Nếu một policy domain phải import HTTP client hoặc UI formatter chỉ để dùng lại phép tính, có thể ranh giới phụ thuộc bị kéo sai. Một **pure function** hoặc module chính sách có tên rõ thường dễ kiểm thử và ít phụ thuộc hơn một tiện ích đa năng không xác định chủ sở hữu.

### 12.1. Làm tròn tiền: cùng số học nhưng khác hợp đồng

Với khoản tiền, thay đổi thứ tự làm tròn có thể tạo chênh lệch từng đơn vị:

~~~typescript
const subtotalVnd = 35_801;

const discountAfterWholeSubtotal =
  Math.floor(subtotalVnd * 90 / 100);

// Đây không nhất thiết bằng làm tròn từng dòng hàng rồi cộng.
~~~

Nếu bản cũ làm tròn trên **tổng**, bản mới chia thành nhiều helper làm tròn từng **thành phần**, kết quả có thể khác. Test ở các giá trị tạo phần lẻ là cần thiết. Với dữ liệu tiền thật, nên chọn kiểu tiền có cơ chế biểu diễn/rounding rõ và không dùng số dấu phẩy động tùy tiện cho các phép cộng dồn quan trọng.

## 13. Đừng biến hai biến thể thành một hàm chứa nhiều cờ

Một anti-pattern phổ biến là gom toàn bộ khác biệt vào một hàm duy nhất:

~~~typescript
function quoteDeliveryWithFlags(
  input: QuoteInput,
  isPartner: boolean,
  usePartnerDiscount: boolean,
  usePartnerRounding: boolean
): number {
  // Mỗi flag mở thêm một nhánh;
  // những tổ hợp không thuộc bất kỳ chính sách nào cũng có thể tồn tại.
  throw new Error("Not implemented: example of a risky interface");
}
~~~

Ba cờ boolean cho phép **tám tổ hợp** về mặt kỹ thuật, nhưng nghiệp vụ ví dụ chỉ có hai cấu hình có ý nghĩa. Cấu trúc như vậy tạo những trạng thái vô nghĩa, làm việc kiểm thử và giải thích hợp đồng trở nên khó hơn.

Nếu cần một điểm truy cập chung ở mức điều phối, hãy dùng loại kênh có tên và chuyển tới chính sách thích hợp, không làm mọi tổ hợp cờ trở thành API công khai:

~~~typescript
function quoteByChannel(
  channel: Channel,
  input: QuoteInput
): number {
  switch (channel) {
    case "WEB":
      return quoteWebAfter(input);
    case "PARTNER":
      return quotePartnerAfter(input);
  }
}
~~~

Ở đây, hàm điều phối không **định nghĩa lại** các chính sách chiết khấu. Phần trùng có một nơi sở hữu, còn từng kênh vẫn có hàm rõ trách nhiệm. Khi số biến thể và độ phức tạp tăng, có thể cân nhắc chiến lược theo kênh; với hai biến thể nhỏ, hai hàm tường minh có thể là giải pháp đơn giản nhất.

## 14. Kiểm thử chống lặp sai chính sách theo thời gian

Hợp nhất mã là quyết định thiết kế cho **những thay đổi trong tương lai**, không chỉ cho bản build hiện tại. Vì thế, test cần bảo vệ hai nhóm phát biểu:

1. **Cơ chế chung:** khi đổi bậc quãng đường, cả WEB và PARTNER phải nhận thay đổi đó theo cùng quy tắc.
2. **Chính sách riêng:** khi đổi ưu đãi PARTNER, WEB không được tự thay đổi theo.

Để diễn đạt rõ, có thể thêm test cấu hình hoặc test theo hợp đồng quy định mức phụ phí và tỷ lệ từng kênh. Không bắt buộc đóng băng mọi số trong nhiều test; nhưng ít nhất phải có test nghiệp vụ đủ để phát hiện việc vô tình thay đúng một chính sách bằng giá trị của chính sách kia.

### 14.1. Khi một biến thể thực sự tách quy tắc

Giả sử sau này PARTNER có bậc khối lượng khác WEB. Khi đó, phép **deliveryBaseFeeVnd** không còn là tri thức chung trọn vẹn. Đừng cố thêm nhiều điều kiện vào helper rồi xem hai luồng vẫn giống nhau.

Thay vào đó:

- Xác nhận với người sở hữu rằng quy tắc đã thực sự tách.
- Cập nhật bảng biến thể và test, trong đó một số đầu vào nay được **kỳ vọng khác nhau**.
- Xem phần chung còn lại là gì: có thể chỉ là công thức tính bậc, còn hệ số thuộc chính sách kênh.
- Chọn cấu trúc phù hợp, chẳng hạn hai policy độc lập dùng chung hàm tính **số bậc**, hoặc không chia sẻ nếu cơ chế cũng đã khác.

Một abstraction tốt cho phép **chung những gì phải chung** và **khác những gì được phép khác**. Nếu thay đổi một kênh đòi sửa helper chung theo cách đầy cờ, đó là tín hiệu cần đánh giá lại ranh giới.

## 15. Từ test đơn vị đến test tích hợp

Với đoạn code thuần như ví dụ phí nền, unit test đủ để kiểm tra công thức và phân nhánh. Nhưng trong hệ thống thật, một kết quả có thể đi qua nhiều tầng:

~~~mermaid
flowchart LR
  INPUT["Request WEB/PARTNER"] --> ADAPTER["Parse và validate"]
  ADAPTER --> QUOTE["Policy báo giá"]
  QUOTE --> RESPONSE["DTO/response"]
  RESPONSE --> UI["Giao diện hiển thị"]
~~~

Cần cân nhắc test ở các ranh giới:

| Tầng | Câu hỏi test | Vì sao cần? |
| --- | --- | --- |
| **Đơn vị** | Công thức và các nhánh có đúng? | Phát hiện sai tính toán và sai biến thể. |
| **Ứng dụng** | Đã chọn đúng kênh, truyền đúng dữ liệu chưa? | Bắt lỗi caller gọi nhầm implementation hoặc đổi mapping. |
| **Hợp đồng API** | Dữ liệu trả về có đúng tên trường, đơn vị, mã lỗi không? | Bảo vệ client và hệ thống ngoài. |
| **Tích hợp** | Các kết quả có được lưu/phát theo đúng nghĩa vụ không? | Bảo vệ side effect và dữ liệu quan sát được. |
| **Luồng nghiệp vụ quan trọng** | Người dùng của từng kênh có nhận đúng phí và thông báo không? | Phát hiện sai lệch mà unit test độc lập có thể bỏ sót. |

Không nhất thiết chạy test E2E cho mọi tổ hợp đầu vào. Phân phối test theo rủi ro: phần công thức và biên ở unit test; các hợp đồng và hành vi liên tầng ở test tích hợp/E2E có chọn lọc.

## 16. Quy trình hợp nhất mã an toàn từ đầu tới cuối

### Bước 1 — Khoanh vùng trùng lặp và xác định biến thể

Đánh dấu những khối có cấu trúc giống, liệt kê caller và các khác biệt hiện có. Đọc lịch sử PR hoặc lỗi liên quan để xem sự giống nhau là yêu cầu chung hay chỉ là kết quả của sao chép. Nếu chưa rõ chủ sở hữu chính sách, không gộp ngay.

### Bước 2 — Viết bảng chung/riêng

Dùng một bảng như phần 2: phí nền chung, phụ phí và ưu đãi theo kênh. Với mỗi khác biệt, ghi lý do nghiệp vụ và người chịu trách nhiệm. Bảng này là cơ sở chọn phạm vi Extract Function.

### Bước 3 — Xác nhận hợp đồng và tạo oracle độc lập

Chọn case đúng biên, case kích hoạt từng nhánh riêng và case làm hai biến thể cho kết quả khác nhau. Tính expected theo đặc tả, không theo helper vừa trích xuất. Nếu mã cũ sai yêu cầu, phân loại rõ bug cần sửa riêng.

### Bước 4 — Ghi hành vi hiện tại, bao gồm side effect

Chạy characterization/differential test trên những đường thực thi có ý nghĩa, ghi nhận lỗi, thứ tự thao tác và trường hợp đặc biệt. Với thời gian, random hoặc dữ liệu bên ngoài, kiểm soát đầu vào để kết quả có thể lặp lại.

### Bước 5 — Trích xuất phần chung nhỏ nhất

Trước tiên áp dụng Extract Function cho đúng cơ chế chung; giữ các nhánh chính sách riêng. Tránh đổi tên công khai, loại lỗi hoặc thứ tự làm tròn cùng lúc nếu không cần thiết. Mỗi bước chạy test trước–sau cho cả biến thể.

### Bước 6 — Di chuyển caller và loại bỏ bản sao

Kiểm tra các caller đã sử dụng đúng biến thể, không còn nhánh trùng của quy tắc chung bị bỏ sót. Nếu còn wrapper tương thích, ghi rõ thời điểm có thể gỡ. Với API công khai, không xóa chữ ký đang được consumer dùng mà không có kế hoạch chuyển đổi.

### Bước 7 — Đánh giá kết quả theo bảo trì

Một thay đổi của **cơ chế chung** có còn đòi sửa nhiều bản sao không? Một thay đổi chính sách **PARTNER** có làm thay đổi WEB không? Test có phát hiện sai khác quan trọng không? Số dòng có giảm nhưng số cờ điều khiển tăng mạnh không?

**Tiêu chí đạt** không chỉ là test xanh hoặc code ngắn, mà là **trách nhiệm và khả năng thay đổi rõ hơn**, với hành vi mỗi kênh được bảo vệ.

## 17. Chỉ số nào hỗ trợ quyết định và kiểm chứng?

| Chỉ số/tín hiệu | Cách dùng | Giới hạn |
| --- | --- | --- |
| **Số đoạn mã giống nhau** | Khoanh vùng ứng viên để đọc. | Trùng cú pháp không đồng nghĩa trùng chính sách. |
| **Số nơi sửa khi thay cùng quy tắc** | Nhận diện chi phí cập nhật và rủi ro bỏ sót. | Thay đổi xuyên tầng hợp lệ vẫn có thể sửa nhiều file. |
| **Số nhánh biến thể** | Phát hiện một helper chung bắt đầu chứa nhiều cờ. | Có nhiều biến thể vẫn hợp lý nếu hợp đồng rõ ràng. |
| **Số trường hợp kiểm thử phân biệt** | Đảm bảo test kích hoạt các khác biệt có chủ đích. | Chỉ số đếm case không thay thế chất lượng expected. |
| **Độ bao phủ nhánh/mutation** | Tìm nhánh chưa được chạy hoặc phép toán sai mà test không bắt. | Coverage cao không chứng minh đặc tả đúng. |
| **Lịch sử lỗi hồi quy** | Đánh giá trùng lặp từng gây lệch kết quả hoặc update thiếu. | Không có lỗi được ghi lại chưa có nghĩa không có rủi ro. |
| **Độ kết dính của phần chung** | Xem helper có một trách nhiệm và phụ thuộc ít không. | Không nên đánh giá chỉ bằng tên lớp hoặc số dòng. |

Một tín hiệu mạnh sau refactor: thay đổi **hệ số phí nền** được thực hiện ở một chỗ với test cho cả hai kênh, trong khi sửa chính sách ưu đãi riêng không kéo theo sửa mã của kênh kia.

## 18. Phản ví dụ: những trường hợp không nên hợp nhất

### 18.1. Hai chính sách có vòng đời độc lập

Chương trình dùng thử và chính sách trả hàng cùng đang có thời hạn 14 ngày. Một hàm chung **isWithin14Days** có thể khiến hai nhóm nghiệp vụ bị ràng buộc, nhất là nếu không có chủ sở hữu chung. Trùng logic so sánh thời gian có thể dùng chung **cơ chế toán học**, nhưng chính sách **số ngày và cách tính hạn** nên có nơi sở hữu độc lập.

### 18.2. Hai hàm trông giống nhưng khác thứ tự tác dụng phụ

Một kênh phải xác thực đối tác trước khi ghi yêu cầu, kênh khác cần ghi audit từ chối trước khi trả lỗi. Chỉ hợp nhất khi có test chứng minh những khác biệt hành vi này vẫn được giữ, hoặc khi yêu cầu đã xác nhận chúng có thể thống nhất.

### 18.3. Tạo một utility khổng lồ

Chuyển tính phí, định dạng tiền, xác thực HTTP và gửi email vào **CommonUtils** chỉ vì có đoạn mã trùng có thể hình thành **Large Class** và phụ thuộc sai tầng. Một nơi dùng chung nên có **chức năng và lý do thay đổi đủ cụ thể**.

### 18.4. “Đừng lặp lại” bị hiểu thành “không có dòng nào giống”

Một adapter CSV và một adapter JSON có thể cùng gán các trường **customerId**, **orderId**, **amount**. Việc giữ hai mapper riêng có thể phản ánh hai hợp đồng tích hợp, dù có vài dòng tương tự. Chỉ hợp nhất những phần có chung ngữ nghĩa và chi phí bảo trì thực sự, không đặt mục tiêu xóa mọi sự lặp ở cấp cú pháp.

### 18.5. Test tạo quá nhiều phụ thuộc vào implementation

Nếu test khẳng định mọi helper nội bộ được gọi đúng N lần, Extract Function có thể bị coi là thất bại dù kết quả và hành vi bên ngoài giữ nguyên. Chỉ khóa thứ tự/call count khi đó là **hợp đồng có ý nghĩa**; còn lại, ưu tiên test kết quả nghiệp vụ và các side effect quan trọng.

## 19. Bài tập tự đánh giá

### Bài A — Đã đủ để hợp nhất chưa?

Hai chức năng trả hàng và hủy hợp đồng đều kiểm tra **daysSincePurchase <= 14**. Chúng do hai nhóm nghiệp vụ quản lý, chưa có dữ liệu về lịch sử thay đổi.

**Hướng phân tích:** Chưa đủ bằng chứng. Cần xác nhận hai hạn mức có cùng đặc tả, ngày hiệu lực, người sở hữu và lý do thay đổi không. Có thể dùng chung phép tính thời lượng thuần nếu hữu ích, nhưng không tự động dùng chung chính sách 14 ngày.

### Bài B — Thiết kế test nào phát hiện lỗi gộp nhầm giảm giá?

Sau refactor, người sửa áp dụng **GOLD 90%, Math.floor** cho cả WEB lẫn PARTNER. Các test hiện tại đều dùng **STANDARD, không express**.

**Hướng phân tích:** Test hiện tại không kích hoạt nhánh khác biệt. Bổ sung case **3,01 km, 1,01 kg, express, GOLD** với WEB **32.220** và PARTNER **37.573**. Test theo đặc tả từng kênh và differential trước–sau sẽ phát hiện sai.

### Bài C — Một lỗi biên của phần chung

Người sửa thay **Math.ceil(distanceKm)** bằng **Math.floor(distanceKm)**. Test chỉ dùng khoảng cách nguyên như 3 và 4 km.

**Hướng phân tích:** Các test số nguyên có thể không phân biệt được hai phép làm tròn. Cần case **3,01 km** hoặc **3,99 km** để kiểm tra tăng một bậc ngay sau ngưỡng 3 km, đồng thời test đúng tại 3 km.

### Bài D — Differential test xanh nhưng nghiệp vụ sai

Cả hàm cũ và mới cùng tính phụ phí weight bằng **2.751 VND** dù tài liệu sản phẩm đã đổi thành **3.000 VND**. Tất cả before–after test đều xanh.

**Hướng phân tích:** Đồng nhất trước–sau không chứng minh đúng đặc tả. Cần test độc lập từ chính sách mới; xử lý thay đổi giá bằng một bug fix/policy change có mục tiêu, không nhập nhằng với refactor cấu trúc.

### Bài E — Side effect thay đổi

Một đoạn mã trùng vừa ghi audit vừa thực thi hoàn tiền. Sau khi trích xuất helper, đường bị từ chối trả về trước **audit.recordAttempt**, trong khi hệ thống yêu cầu ghi tất cả nỗ lực.

**Hướng phân tích:** Đó là hồi quy hành vi. Test cần kiểm tra sự kiện audit xảy ra ở cả đường cho phép và từ chối, đúng điều kiện bảo mật và thứ tự theo hợp đồng. Refactor phải giữ nghĩa vụ ấy hoặc tách thay đổi được chấp thuận.

### Bài F — Có nên xóa mọi nhánh riêng của kênh?

Hai kênh WEB/PARTNER cùng dùng công thức phí nền, nhưng phụ phí và tỷ lệ GOLD khác nhau. Reviewer yêu cầu bỏ hai hàm và chỉ có một **calculateFee(input, channel, usePartnerRounding)**.

**Hướng phân tích:** Cần đánh giá ranh giới và các tổ hợp không hợp lệ. Có thể giữ hai policy rõ tên gọi, dùng chung hàm phí nền. Một hàm với nhiều cờ độc lập có thể làm trách nhiệm khó hiểu hơn và tăng diện kiểm thử mà không giải quyết thêm sự trùng lặp đáng kể.

## 20. Checklist trước khi gửi pull request hợp nhất mã

- **Bằng chứng:** các đoạn giống nhau có thực sự đại diện cùng tri thức/cơ chế, hay chỉ trùng ngẫu nhiên?
- **Chủ sở hữu:** phần chung và phần riêng do thành phần nào chịu trách nhiệm?
- **Biến thể:** có bảng đầy đủ các khác biệt được phép tồn tại và trường hợp kích hoạt chúng không?
- **Oracle:** expected của test được lấy từ đặc tả độc lập chứ không phải tự tính bằng implementation mới?
- **Hồi quy:** đã so trước–sau cho **từng biến thể**, kể cả trường hợp biên, giá trị không hợp lệ, ưu tiên lỗi?
- **Tác dụng phụ:** thao tác quan sát được, thứ tự, ngoại lệ và nghĩa vụ audit có được giữ?
- **Tương thích:** có giữ hợp đồng API, đơn vị, làm tròn, dữ liệu lưu trữ và caller bên ngoài?
- **Phân chia trách nhiệm:** đã trích xuất đúng phần chung mà không ép chính sách độc lập vào một bộ cờ?
- **Phạm vi kiểm thử:** unit test, contract test và integration test có được phân bổ theo rủi ro?
- **Tiêu chí hoàn tất:** thay đổi quy tắc chung ít điểm sửa hơn và biến thể riêng vẫn có thể thay đổi độc lập?

Một mô tả pull request rõ ràng có thể là:

> **Vấn đề:** WEB và PARTNER nhân bản công thức bậc quãng đường/khối lượng, có nguy cơ sửa thiếu khi đổi hệ số.  
> **Phạm vi chung:** trích xuất deliveryBaseFeeVnd, giữ nguyên công thức.  
> **Phạm vi riêng:** WEB express 11.250 VND, GOLD 90% làm tròn xuống; PARTNER express 15.000 VND, GOLD 95% làm tròn gần nhất.  
> **Kiểm chứng:** bảng fixture độc lập cho các biên 3 km, 1 kg, express, GOLD và giá trị không hợp lệ; differential test cho cả hai kênh.  
> **Không thay đổi:** chữ ký API, hợp đồng lỗi và dữ liệu kết quả của từng kênh.

Cách diễn đạt này cho reviewer một **cam kết hành vi có thể kiểm chứng**, thay vì chỉ nhận xét “đã giảm mã trùng lặp”.

## Kết luận

Hợp nhất Duplicate Code an toàn bắt đầu bằng việc **nhìn rõ các biến thể**, chứ không bắt đầu từ nút Extract Function. Cần xác nhận phần tri thức thật sự chung, ghi nhận khác biệt có chủ đích, tạo expected độc lập, kiểm thử trước–sau của từng biến thể và kiểm tra cả trường hợp biên, lỗi, làm tròn, tác dụng phụ và hợp đồng tích hợp. Differential test bảo vệ tính tương đương; test theo đặc tả bảo vệ tính đúng; characterization test giúp kiểm soát hành vi cũ chưa được mô tả đầy đủ. Khi các lớp kiểm thử bổ trợ nhau, ta có thể **chia sẻ phần phải cùng thay đổi và giữ riêng phần có lý do thay đổi khác nhau**, từ đó giảm rủi ro bảo trì mà không đánh mất ngữ nghĩa nghiệp vụ.
