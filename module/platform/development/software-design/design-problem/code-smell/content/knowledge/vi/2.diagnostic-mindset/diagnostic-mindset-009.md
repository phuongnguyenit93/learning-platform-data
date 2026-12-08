# Chọn thay đổi nhỏ đủ kiểm chứng thay vì viết lại toàn bộ

Khi gặp một đoạn mã khó hiểu, có nhiều nhánh hoặc phải sửa ở nhiều chỗ, phản ứng dễ gặp là: “Viết lại cho sạch sẽ từ đầu”. Cách đó có thể hấp dẫn vì cho phép thiết kế một cấu trúc mới, nhưng đồng thời buộc nhóm phải chứng minh quá nhiều giả định về hành vi, dữ liệu, tích hợp và nghiệp vụ cùng lúc.

Trong chương **Tư duy chẩn đoán** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, mục tiêu là nhận diện các dấu hiệu như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* để đánh giá rủi ro về trách nhiệm và khả năng bảo trì. Từ đó, người học cần **quan sát và kiểm chứng trước khi chọn kỹ thuật refactoring**, thay vì sửa máy móc chỉ vì thấy “mã có mùi”.

Nguyên tắc của bài này: **chọn đơn vị thay đổi nhỏ nhất có thể mang lại một cải thiện đáng giá và có đủ bằng chứng để xác nhận nó an toàn**. “Nhỏ” nói về **phạm vi hành vi, phụ thuộc và rủi ro cần xác minh**, không đơn thuần là số dòng mã trong diff.

## 1. Vì sao viết lại toàn bộ thường khó kiểm chứng?

Giả sử một lớp xử lý đơn hàng có 1.200 dòng, vừa tính giá, áp dụng mã giảm giá, tính phí giao hàng, ghi database vừa gửi sự kiện. Lớp đó có biểu hiện *Large Class* và một số phương thức *Long Method*. Có hai hướng tiếp cận:

| Hướng | Phạm vi | Khả năng kiểm chứng | Rủi ro thường gặp |
| --- | --- | --- | --- |
| Viết lại toàn bộ lớp và chuyển mọi luồng sang lớp mới trong một lần | Nhiều quy tắc, caller, side effect cùng đổi | Khó xác định thay đổi nào gây sai lệch; nhiều trường hợp phải kiểm tra lại | Bỏ sót hành vi ít được tài liệu hóa, khác thứ tự sự kiện, lỗi dữ liệu, tăng thời gian review và rollback |
| Khoanh vùng một trách nhiệm, tạo test làm mốc, rồi tách từng phần | Một quy tắc hoặc ranh giới rõ ràng mỗi bước | Có thể so sánh trước/sau theo trường hợp cụ thể, dễ khoanh vùng lỗi | Cần theo dõi kiến trúc đích; nếu chia quá vụn có thể sinh lớp trung gian không cần thiết |

Refactoring theo bước nhỏ thường giúp:

- **Giảm số giả thuyết phải kiểm tra cùng lúc.** Nếu chỉ trích xuất phép tính tổng hàng hóa, ta tập trung vào đầu vào, kết quả và tác động của phép tính đó.
- **Đơn giản hóa review.** Người review nhìn được mục đích của diff và nhận ra sự thay đổi hành vi ngoài dự kiến.
- **Phục hồi dễ hơn.** Một bước độc lập thường dễ hoàn tác hơn cuộc thay thế đồng thời nhiều luồng.
- **Cho phép dừng đúng lúc.** Nếu cải thiện đạt mục tiêu bảo trì, không cần tiếp tục trừu tượng hóa vì “đang tiện tay”.
- **Tạo dữ liệu để quyết định bước kế tiếp.** Test, lịch sử thay đổi và chỉ số có thể chứng minh giả thuyết ban đầu đúng hoặc sai.

Điều đó **không có nghĩa mọi thay đổi đều phải nằm trong một file hay một commit nhỏ xíu**. Tách một trách nhiệm có thể đòi hỏi chỉnh vài caller và test tích hợp. Đơn vị hợp lý là đơn vị **có thể giải thích, kiểm tra và triển khai an toàn**, dù số dòng thay đổi lớn hay nhỏ.

## 2. Tư duy chẩn đoán: từ “mùi mã” đến giả thuyết có thể bác bỏ

Code smell là **tín hiệu rủi ro**, không phải bằng chứng rằng chương trình đang sai hoặc mọi dòng đều cần được viết lại. Trước khi chỉnh sửa, hãy diễn đạt vấn đề theo chuỗi:

> **Quan sát → Nguy cơ → Bằng chứng → Giả thuyết → Thay đổi tối thiểu → Kiểm chứng.**

Ví dụ:

| Thành phần | Minh họa với tính giá đơn hàng |
| --- | --- |
| Quan sát | Phương thức tính giá chứa nhiều bước: cộng tiền hàng, giảm giá hội viên, mã giảm giá, phí giao hàng. |
| Nguy cơ | Thay đổi một quy tắc có thể ảnh hưởng thứ tự áp dụng giảm giá hoặc điều kiện miễn phí giao hàng. |
| Bằng chứng cần tìm | Đặc tả giá, test hiện có, dữ liệu lỗi gần đây, nhánh xử lý thực tế, caller đang dùng kết quả. |
| Giả thuyết | Tách phép tính tổng tiền hàng thành hàm thuần sẽ làm trách nhiệm rõ hơn mà không đổi tổng tiền được tính. |
| Thay đổi nhỏ | Chỉ *Extract Function* phần cộng tiền hàng; giữ nguyên phần còn lại. |
| Kiểm chứng | Chạy các test biên, so sánh đầu ra trước/sau và kiểm tra diff; đánh giá độ dễ hiểu. |

Giả thuyết tốt phải có khả năng **bị bác bỏ**. Chẳng hạn: “Sau khi trích xuất, tổng tiền của đơn hội viên có mã giảm giá thay đổi” là bằng chứng rằng bước refactoring chưa bảo toàn hành vi. “Mã trông đẹp hơn” không đủ để xác nhận an toàn.

### Xác định hợp đồng cần giữ

Trước khi refactor, phải biết **hành vi nào đang được cam kết**. Tùy hệ thống, đó có thể là:

- Giá trị trả về, cách làm tròn, thứ tự áp dụng ưu đãi, điều kiện ở giá trị biên.
- Ngoại lệ hoặc lỗi API, tính tương thích với các caller.
- Ghi database, số lần gửi sự kiện, thứ tự gọi dịch vụ ngoài và khả năng xử lý lại.
- Tính ổn định khi có dữ liệu thiếu, dữ liệu trùng hoặc tình huống đồng thời.
- Giới hạn hiệu năng hoặc thời hạn xử lý nếu thuộc hợp đồng vận hành.

**Test ghi nhận hành vi hiện tại** (*characterization test*) giúp làm mốc khi mã thiếu đặc tả. Tuy nhiên, nếu hành vi hiện tại sai so với yêu cầu đã được xác nhận thì phải có **test theo đặc tả đúng** và sửa lỗi trong một bước riêng. Không nên giữ nguyên bug chỉ để test refactoring “xanh”.

## 3. Ví dụ từng bước: tách phép tính nhỏ khỏi phương thức tính giá

Giả sử hệ thống bán hàng có quy tắc hiện hành:

1. Tổng tiền hàng bằng tổng `đơn giá × số lượng` của các dòng hàng.
2. Hội viên `gold` được giảm 5% trên tổng tiền hàng, làm tròn xuống theo đồng.
3. Mã giảm giá, nếu có, được áp dụng trên số tiền **sau giảm giá hội viên**; tiếp tục làm tròn xuống.
4. Sau các giảm giá, nếu giá trị còn lại từ 500.000đ thì miễn phí giao hàng; nếu không, cộng 30.000đ.
5. Đầu vào hợp lệ: đơn giá và số lượng là số nguyên không âm, phần trăm mã giảm giá là số nguyên từ 0 đến 100. Việc xác thực diễn ra ở ranh giới gọi hàm.

Đoạn TypeScript sau mô tả logic đang có:

```ts
type Membership = "regular" | "gold";

type LineItem = {
  unitPriceVnd: number;
  quantity: number;
};

type Cart = {
  items: readonly LineItem[];
  membership: Membership;
  couponPercent?: number;
};

function calculateTotalVnd(cart: Cart): number {
  let subtotal = 0;
  for (const item of cart.items) {
    subtotal += item.unitPriceVnd * item.quantity;
  }

  let afterDiscount = subtotal;
  if (cart.membership === "gold") {
    afterDiscount -= Math.floor(subtotal * 0.05);
  }
  if (cart.couponPercent) {
    afterDiscount -= Math.floor(afterDiscount * cart.couponPercent / 100);
  }

  const shippingFee = afterDiscount >= 500_000 ? 0 : 30_000;
  return afterDiscount + shippingFee;
}
```

Phương thức trên chưa nhất thiết là *Long Method* nghiêm trọng: nó tương đối ngắn và mô tả một quy trình cụ thể. Nhưng nếu trong hệ thống thực tế nó còn xen nhiều kiểm tra tồn kho, log, gọi API và các loại khuyến mại, phần cộng tiền hàng có thể là **ranh giới hợp lý đầu tiên để trích xuất**. Ta cần xác minh ranh giới đó có lợi, thay vì tự động tách mọi dòng thành một hàm.

### Bước A — Viết lại đặc tả thành các trường hợp kiểm thử

Trước khi sửa cấu trúc, thiết lập mốc cho các hành vi dễ bị ảnh hưởng. Ví dụ dùng Vitest:

```ts
import { expect, it } from "vitest";
import { calculateTotalVnd } from "./pricing";

function totalFor(
  amount: number,
  membership: "regular" | "gold" = "regular",
  couponPercent?: number
): number {
  return calculateTotalVnd({
    items: [{ unitPriceVnd: amount, quantity: 1 }],
    membership,
    couponPercent,
  });
}

it("giữ ngưỡng miễn phí giao hàng sau giảm giá", () => {
  expect(totalFor(499_999)).toBe(529_999);
  expect(totalFor(500_000)).toBe(500_000);
  expect(totalFor(500_000, "gold")).toBe(505_000);
  expect(totalFor(500_000, "regular", 10)).toBe(480_000);
});

it("giữ cách làm tròn giảm giá theo đồng", () => {
  expect(totalFor(101, "regular", 1)).toBe(30_100);
});

it("tính đúng nhiều dòng hàng và đơn rỗng", () => {
  expect(calculateTotalVnd({
    items: [
      { unitPriceVnd: 200_000, quantity: 2 },
      { unitPriceVnd: 100_000, quantity: 1 },
    ],
    membership: "regular",
  })).toBe(500_000);

  expect(calculateTotalVnd({
    items: [],
    membership: "regular",
  })).toBe(30_000);
});
```

Các kỳ vọng đã được tính theo **quy tắc giả định của ví dụ**. Trong dự án thật, phải đối chiếu chúng với yêu cầu đang có hiệu lực; không nên sao chép kỳ vọng chỉ vì mã cũ trả ra kết quả đó.

Nhóm test trên bao phủ **ngưỡng 499.999/500.000đ, thứ tự giảm giá, cách làm tròn, nhiều dòng hàng và đơn rỗng**. Để bảo vệ một hệ thống lớn hơn, còn cần xem lỗi đầu vào, side effect, tích hợp với thanh toán và các trường hợp từng gây sự cố.

### Bước B — Thực hiện đúng một thay đổi cấu trúc

Giả thuyết của bước này chỉ là: “Trích xuất cách cộng tiền hàng sẽ làm trách nhiệm rõ ràng hơn mà không đổi kết quả.” Ta dùng kỹ thuật **Extract Function**, không thay công thức giảm giá hoặc ngưỡng giao hàng.

Phần diff cốt lõi:

```diff
+function subtotalOf(items: readonly LineItem[]): number {
+  let subtotal = 0;
+  for (const item of items) {
+    subtotal += item.unitPriceVnd * item.quantity;
+  }
+  return subtotal;
+}
+
 function calculateTotalVnd(cart: Cart): number {
-  let subtotal = 0;
-  for (const item of cart.items) {
-    subtotal += item.unitPriceVnd * item.quantity;
-  }
+  const subtotal = subtotalOf(cart.items);

   let afterDiscount = subtotal;
   // Các bước giảm giá và giao hàng giữ nguyên.
```

Sau thay đổi, `calculateTotalVnd` vẫn dùng **cùng subtotal**, thứ tự giảm giá, phép làm tròn và điều kiện miễn phí giao hàng như trước. Hàm mới `subtotalOf` chỉ nhận dữ liệu cần cho một trách nhiệm; nó không tự ghi trạng thái, gọi mạng hoặc phụ thuộc vào cấu hình toàn cục.

Đây là một **bước nhỏ đủ kiểm chứng** vì ta có thể trả lời chính xác: “Điều gì thay đổi?” — cách tổ chức phép cộng tiền hàng. “Điều gì phải giữ nguyên?” — toàn bộ giá trị tổng tiền và tác động bên ngoài. Nếu test thất bại, phạm vi điều tra rất hẹp.

### Bước C — Kiểm tra tính tương đương và xem cải thiện có thực

Sau khi thay đổi:

1. Chạy các test đã có, đặc biệt các trường hợp biên và tích hợp liên quan.
2. Kiểm tra diff để chắc chắn không vô tình thay điều kiện `>= 500_000`, công thức `Math.floor` hoặc thứ tự giảm giá.
3. Đối chiếu đầu ra trước/sau bằng tập dữ liệu đại diện; khi phù hợp, có thể so sánh theo bộ dữ liệu hồi quy hoặc property-based test.
4. Xem tên `subtotalOf` và vị trí đặt hàm đã làm trách nhiệm rõ hơn hay chỉ tạo một lớp gián tiếp không có lợi.
5. Chỉ tiếp tục tách bước khác nếu vẫn có một rủi ro cụ thể đáng giải quyết.

Test xanh **không tự động chứng minh tương đương hoàn toàn**: test chỉ bao phủ các trường hợp đã chọn. Cần kết hợp hiểu biết về hợp đồng, đọc diff, test biên và test tích hợp khi có side effect.

### Bước D — Nếu phát hiện bug hoặc yêu cầu mới, xử lý thành mục tiêu riêng

Giả sử nghiệp vụ nói: “Ngưỡng miễn phí giao hàng phải xét trên tổng tiền hàng **trước mọi giảm giá**.” Khi đó việc đổi:

```diff
-const shippingFee = afterDiscount >= 500_000 ? 0 : 30_000;
+const shippingFee = subtotal >= 500_000 ? 0 : 30_000;
```

**không phải refactoring thuần túy**, vì ví dụ đơn hội viên `gold` có tổng tiền hàng 500.000đ sẽ chuyển từ phí 30.000đ sang miễn phí. Nếu quy tắc “trước giảm giá” đã có từ trước và mã thực hiện sai, đây là **bug fix**; nếu quy tắc vừa được thay đổi, đây là **requirement change**. Cần test nghiệp vụ mới và quyết định có hiệu lực rõ ràng.

Vì vậy, khi mục tiêu ban đầu là tách phép cộng tiền hàng, **đừng tự ý chỉnh luôn điều kiện giao hàng**. Có thể kết hợp nhiều mục tiêu trong một đợt phát triển, nhưng từng mục tiêu cần được ghi nhận và xác minh riêng.

## 4. Chọn “lát cắt” thay đổi bằng phạm vi ảnh hưởng

Số dòng mã không dự đoán đầy đủ rủi ro. Một thay đổi một dòng trong hàm dùng chung cho toàn hệ thống có thể nguy hiểm hơn việc trích xuất 50 dòng logic thuần chỉ có một caller.

Khi chọn một bước refactoring, đánh giá năm câu hỏi:

| Câu hỏi | Một bước có xu hướng an toàn hơn khi... | Khi cần thu hẹp hoặc bổ sung bảo vệ |
| --- | --- | --- |
| **Trách nhiệm nào cần làm rõ?** | Có một phép tính, một nhánh hay một quy tắc có tên rõ ràng. | Bước đề xuất phải thiết kế lại nhiều luồng nghiệp vụ cùng lúc. |
| **Ai phụ thuộc vào nó?** | Số caller và điểm tích hợp đã biết, hợp đồng ổn định. | Có API công khai, consumer ngoài nhóm, callback, event hoặc dữ liệu dùng chung. |
| **Có mốc kiểm chứng không?** | Có test hoặc có thể tạo characterization test cho đầu vào/đầu ra quan trọng. | Không tái hiện được hành vi hiện tại, đặc biệt với I/O và trạng thái. |
| **Có thể phát hành hoặc hoàn tác riêng không?** | Bước thay đổi khép kín, không cần đồng bộ nhiều phiên bản không tương thích. | Có migration dữ liệu, chuyển giao giữa nhiều service hoặc ràng buộc thời điểm. |
| **Lợi ích đo/quan sát được là gì?** | Giảm trùng lặp thực sự, trách nhiệm rõ hơn, test dễ viết hơn. | Chỉ thêm abstraction để mã có vẻ “chuẩn”, chưa có nhu cầu cụ thể. |

Một giả thuyết kiểm chứng tốt có thể viết:

> “Trích xuất phần tính subtotal khỏi `calculateTotalVnd` để giảm số trách nhiệm của hàm; kết quả với đơn rỗng, nhiều dòng hàng, hội viên `gold`, coupon và hai phía ngưỡng miễn phí giao hàng phải giữ nguyên.”

Cách diễn đạt này gắn **mục tiêu thiết kế** với **bằng chứng phải thu thập**. Nó cũng đặt ra giới hạn: không thay thứ tự giảm giá, không tạo một pricing engine mới và không sửa hợp đồng bên ngoài trong bước đó.

## 5. Áp dụng theo từng loại code smell

Các smell thường gặp có những “điểm cắt” khác nhau. Không có công thức bắt buộc dùng cùng một kỹ thuật cho mọi trường hợp.

| Dấu hiệu | Một bước nhỏ để thử | Kiểm chứng cần ưu tiên | Tránh làm ngay |
| --- | --- | --- | --- |
| **Long Method** | *Extract Function* cho một bước nghiệp vụ có đầu vào/đầu ra rõ. | Giữ thứ tự xử lý, ngoại lệ, giá trị trả về và side effect. | Tách mọi vài dòng thành một hàm khiến mạch xử lý khó theo dõi. |
| **Large Class** | Chuyển một nhóm trách nhiệm kết dính cao sang lớp riêng, qua ranh giới ổn định. | Các caller, trạng thái chia sẻ, vòng đời đối tượng, giao dịch. | Viết lại toàn bộ lớp khi chưa xác định các trách nhiệm thực sự. |
| **Duplicate Code** | Trích xuất logic chung cho **hai đoạn có cùng ý nghĩa**, có test của cả hai bên. | Kiểm tra các khác biệt nghiệp vụ ẩn, quy tắc biên ở từng caller. | Gộp hai chính sách trông giống nhau nhưng phát triển độc lập. |
| **Feature Envy** | Thử *Move Method* cho phép tính thuộc rõ một đối tượng dữ liệu. | Bất biến, quyền sở hữu dữ liệu, mức phụ thuộc, số lần gọi xuyên ranh giới. | Di chuyển hành vi qua service từ xa chỉ để giảm số chỗ truy cập field. |
| **Shotgun Surgery** | Gom một quy tắc vào một điểm quản lý, chuyển từng caller theo hợp đồng thống nhất. | Đồng nhất kết quả giữa các caller, khả năng chạy đồng thời phiên bản cũ/mới. | Đổi tất cả consumer và chính sách nghiệp vụ trong một lần thiếu cơ chế kiểm chứng. |

Ví dụ về **Duplicate Code**: hai màn hình cùng tính chiết khấu 5% nhưng một màn dùng `Math.floor`, màn còn lại dùng `Math.round`. Trước khi gộp, phải tìm xem đây là **lỗi không nhất quán** hay là **hai quy tắc cố ý khác nhau**. Nếu chưa biết, chưa thể kết luận “trích xuất ngay một hàm chung” là an toàn.

Ví dụ về **Shotgun Surgery**: đổi một mức phí phải sửa ở checkout, hóa đơn và email. Một bước thử nghiệm hợp lý là tạo một nguồn xác định mức phí và cho **một luồng** sử dụng trước, đồng thời dùng contract test đối chiếu kết quả với hệ thống cũ. Khi hành vi được xác minh và ranh giới tương thích rõ ràng, mới chuyển các luồng còn lại.

## 6. Quy trình thực hành: mỗi bước có giả thuyết và điều kiện dừng

```mermaid
flowchart TD
    A["Quan sát code smell hoặc khó khăn bảo trì"] --> B["Xác định hành vi và phạm vi ảnh hưởng"]
    B --> C["Chọn giả thuyết cải thiện cụ thể"]
    C --> D["Thiết lập test và baseline phù hợp"]
    D --> E["Thực hiện một bước có thể kiểm chứng"]
    E --> F{"Test, diff và hợp đồng đều đạt?"}
    F -- "Không" --> G["Hoàn tác hoặc sửa trong phạm vi bước đang làm"]
    G --> D
    F -- "Có" --> H{"Đã đạt mục tiêu thiết kế?"}
    H -- "Có" --> I["Dừng và ghi nhận kết quả"]
    H -- "Chưa" --> C
```

### Trước khi sửa: chọn thông tin có ích

1. **Đọc hành vi và người dùng của đoạn mã.** Xác định caller, nguồn dữ liệu, side effect, trường hợp lỗi và các quy tắc hiện hành.
2. **Tìm bằng chứng rủi ro.** Lịch sử bug, số lần phải sửa cùng một quy tắc, phần mã thường thay đổi cùng nhau, chi phí viết test; chỉ số như số nhánh hoặc độ dài hàm giúp định hướng điều tra.
3. **Phát biểu giả thuyết.** Nêu một khó khăn cụ thể và lý do thay đổi đề xuất sẽ giải quyết nó.
4. **Chọn mốc kiểm chứng.** Có thể là unit test, integration test, contract test, so sánh bản ghi đầu ra, chỉ số latency hoặc khả năng viết test độc lập.

### Trong khi sửa: bảo vệ hành vi

5. **Chia theo ranh giới hành vi.** Ưu tiên phép tính thuần, điểm nối có interface rõ, hoặc phần logic có test đáng tin; tránh trộn việc di chuyển mã với sửa chính sách.
6. **Chạy kiểm tra sau một bước có ý nghĩa.** Nếu diff khó giải thích hoặc test thất bại, xác định nguyên nhân trước khi tiếp tục mở rộng thay đổi.
7. **Kiểm tra tác động gián tiếp.** Một refactoring nhìn có vẻ giữ nguyên output vẫn có thể đổi thứ tự ghi dữ liệu, cách ném lỗi hoặc số lần gọi service.

### Sau khi sửa: đánh giá rồi dừng hoặc tiếp tục

8. **So với mục tiêu ban đầu.** Trách nhiệm đã rõ hơn chưa? Có thể test phần vừa tách độc lập không? Số điểm phải sửa cho một thay đổi tương lai có giảm không?
9. **Kiểm tra chi phí mới.** Có thêm abstraction khó hiểu, nhiều lớp chuyển tiếp, phụ thuộc vòng, bộ nhớ hoặc độ trễ mới không?
10. **Ghi kết quả để review.** PR nên nêu lý do, phạm vi, điều được giữ nguyên, test đã chạy và hạn chế còn lại. Tiếp tục bước kế tiếp chỉ khi có rủi ro cụ thể đáng giải quyết.

**Điều kiện dừng** quan trọng không kém điều kiện bắt đầu. Refactoring không có đích sẽ dễ biến thành một chuỗi thay đổi làm rộng phạm vi, tăng chi phí kiểm thử mà chưa chắc giúp việc bảo trì.

## 7. Không có test thì chọn bước nhỏ như thế nào?

Mã cũ thường có ít test, nhiều phụ thuộc hoặc không thể chạy độc lập. Khi đó, vẫn có thể tiến từng bước:

- **Khoanh vùng hành vi hiện tại.** Tìm đầu vào và đầu ra tiêu biểu, dữ liệu biên, tác động lên database/event và hành vi lỗi; ghi rõ điều gì đã được xác nhận, điều gì còn chưa chắc.
- **Bổ sung characterization test tại ranh giới ổn định.** Ví dụ, test kết quả tính giá của một đơn hàng chuẩn và đơn có giảm giá; test API hoặc tích hợp nếu logic lệ thuộc side effect.
- **Tạo điểm kiểm soát phụ thuộc.** Với đồng hồ, random, API ngoài hoặc dữ liệu động, có thể đưa dependency qua tham số/adapter nhỏ để tạo phép thử lặp lại. Phần này cũng cần kiểm tra vì nó tự là một thay đổi.
- **Chọn thay đổi ít đụng đến trạng thái trước.** Đổi tên, trích xuất phép tính thuần, giảm trùng lặp với dữ kiện rõ ràng thường dễ chứng minh hơn tách một giao dịch nhiều bước.
- **Đối chiếu đầu ra thực tế nếu phù hợp.** Dùng dữ liệu đã khử thông tin nhạy cảm hoặc dữ liệu mô phỏng đại diện, ghi nhận baseline và so sánh sai lệch; không cần sao chép dữ liệu cá nhân vào test.

Nếu không thể xác minh hành vi quan trọng, **thu hẹp phạm vi tiếp** hoặc ưu tiên đầu tư vào khả năng quan sát/test trước khi thay đổi sâu. Một quyết định trì hoãn refactoring chưa đủ bằng chứng có thể đúng đắn hơn việc viết lại cả lớp theo cảm tính.

## 8. Khi nào một thay đổi lớn vẫn hợp lý?

“Chọn thay đổi nhỏ” không đồng nghĩa “không bao giờ viết lại”. Có những trường hợp cần thay thế đáng kể: công nghệ cũ không còn được hỗ trợ, kiến trúc hiện tại không đáp ứng yêu cầu bắt buộc, hoặc chi phí giữ tương thích trong cấu trúc cũ cao hơn xây mới.

Tuy vậy, **quyết định thay thế lớn vẫn cần kế hoạch kiểm chứng**:

| Câu hỏi | Bằng chứng nên có |
| --- | --- |
| Vì sao các bước refactoring nhỏ không đáp ứng mục tiêu? | Phân tích ràng buộc hiện tại, lựa chọn đã thử hoặc bị loại và chi phí tương đối. |
| Hành vi nào phải giữ, hành vi nào được phép đổi? | Hợp đồng API, tiêu chí chấp nhận, chính sách dữ liệu, tiêu chuẩn hiệu năng. |
| Có thể chuyển từng phần không? | Ranh giới module, adapter, contract test, cách chạy hai phiên bản song song hoặc chuyển theo nhóm người dùng. |
| Phát hiện sai khác bằng cách nào? | So sánh kết quả giữa hai phiên bản, canary/feature flag khi phù hợp, chỉ số và cảnh báo. |
| Rút lui khi triển khai lỗi ra sao? | Kế hoạch rollback, xử lý dữ liệu đã di chuyển, tương thích giữa các phiên bản trong giai đoạn chuyển tiếp. |

Với hệ thống liên quan thanh toán hoặc dữ liệu quan trọng, một lần triển khai “big bang” có thể không phù hợp dù mã mới được thiết kế gọn. Có thể xây lõi mới nhưng triển khai **theo từng luồng có thể quan sát**, nhờ đó vẫn giữ được khả năng kiểm chứng từng bước.

## 9. Những sai lầm khi áp dụng “bước nhỏ”

**Chỉ đo độ nhỏ bằng số dòng.** Sửa một điều kiện trong hàm dùng chung có thể tác động hàng chục luồng. Hãy nhìn vào số caller, hợp đồng, side effect và khả năng rollback.

**Trích xuất hàm nhưng đồng thời “sửa cho hợp lý” logic nghiệp vụ.** Việc này trộn refactoring với bug fix hoặc thay đổi yêu cầu. Nếu cần sửa hành vi, lập test theo đặc tả và ghi mục tiêu riêng.

**Dùng test xanh làm giấy chứng nhận tuyệt đối.** Test xanh chỉ chứng minh những gì đã được đưa vào test. Với logic có giao dịch hoặc tương tác nhiều hệ thống, cần đánh giá cả side effect, lỗi, concurrency và dữ liệu thực.

**Tách quá nhiều hàm/lớp mà không tăng độ rõ ràng.** Một hàm một dòng chỉ chuyển tiếp sang hàm khác đôi khi làm người đọc phải nhảy qua nhiều file để hiểu quy tắc. Đo lợi ích bằng trách nhiệm và mức độc lập, không bằng số hàm mới.

**Đòi xóa mọi smell trước khi phát hành.** Không phải smell nào cũng gây rủi ro đáng kể. Ưu tiên phần thay đổi thường xuyên, gây lỗi hoặc khó kiểm chứng, thay vì sửa mã ít được đụng tới chỉ để đạt một ngưỡng công cụ.

**Kéo dài refactoring không có điểm dừng.** Mỗi bước nên có điều kiện thành công và lý do thực hiện bước tiếp. Nếu lợi ích biên thấp hoặc rủi ro tăng, dừng để dành nguồn lực cho nhu cầu có giá trị hơn.

## 10. Tự luyện: chọn một thay đổi nhỏ đủ kiểm chứng

Một dịch vụ đặt hàng có các biểu hiện:

- `OrderService` có hơn 1.000 dòng; phương thức `placeOrder` vừa tính giá, giữ tồn kho, ghi đơn và gửi sự kiện.
- Phí giao hàng xuất hiện trong ba nhánh xử lý, đôi khi phải sửa cả ba khi chính sách đổi.
- Test hiện chỉ kiểm tra một đơn hàng thông thường; thiếu trường hợp mã giảm giá và lỗi thanh toán.
- Nhóm muốn viết lại toàn bộ `OrderService` trong một PR để “xóa sạch code smell”.

**Câu hỏi 1:** Dấu hiệu nào ở trên chỉ là quan sát, và điều gì phải được xác minh trước khi sửa?

**Câu hỏi 2:** Đề xuất bước đầu tiên có phạm vi đủ nhỏ, có giả thuyết, test và tiêu chí dừng rõ ràng.

**Câu hỏi 3:** Nếu quy tắc giao hàng từ ngày mai đổi từ ngưỡng 500.000đ lên 600.000đ, có nên gộp thay đổi đó vào PR đầu tiên không?

### Gợi ý hướng giải

**Câu 1:** *Large Class*, *Long Method*, *Duplicate Code* và khả năng *Shotgun Surgery* là dấu hiệu đáng xem xét, chưa đủ chứng minh mọi phần của lớp đều sai. Cần xác định nơi phát sinh bug thường xuyên, ranh giới giao dịch, thứ tự side effect, cách tính phí thống nhất hay khác nhau theo loại đơn, caller và độ bao phủ test.

**Câu 2:** Ví dụ, chọn **tách riêng phép tính phí giao hàng** nếu quy tắc thật sự giống nhau ở các nhánh. Trước tiên viết characterization/contract test cho ba nhánh, nhất là hai phía ngưỡng miễn phí và đơn có mã giảm giá. Giả thuyết: “Dùng một hàm phí giao hàng chung giúp giảm ba điểm sửa xuống một điểm mà kết quả và side effect vẫn tương đương.” Chỉ trích xuất và chuyển một nhánh trước nếu hệ thống hỗ trợ; kiểm tra test và đối chiếu kết quả. Dừng nếu các nhánh có chính sách khác nhau chưa được xác nhận hoặc refactor làm sai hợp đồng.

**Câu 3:** Đổi ngưỡng là **thay đổi yêu cầu** nếu chính sách mới được phê duyệt, nên có tiêu chí chấp nhận, ngày áp dụng và test riêng. Việc tập trung phí giao hàng là **refactoring**. Có thể lên kế hoạch nối tiếp nhưng không nên âm thầm trộn hai mục tiêu trong bước đầu tiên.

## 11. Checklist trước khi gửi một thay đổi

Trước khi mở PR hoặc chuyển sang bước refactoring kế tiếp, tự trả lời:

1. Mình đang xử lý **rủi ro cụ thể nào** của mã, và có bằng chứng cho rủi ro đó không?
2. Đã viết một **giả thuyết có thể kiểm chứng** thay vì mục tiêu chung chung “làm sạch mã” chưa?
3. Phạm vi thay đổi có thể giải thích bằng **một trách nhiệm hoặc một ranh giới hành vi** không?
4. Đã xác định hợp đồng hiện tại, đặc biệt đầu ra biên, lỗi, trạng thái và side effect chưa?
5. Có test hoặc baseline đủ để đối chiếu trước/sau ở nơi rủi ro cao nhất không?
6. Có trộn thay đổi nghiệp vụ, sửa bug hay tối ưu hiệu năng vào refactoring không; nếu có, đã ghi rõ và kiểm chứng riêng chưa?
7. Diff, kết quả test và mức độ dễ hiểu có chứng minh **lợi ích thực tế** không?
8. Đã xác định **điều kiện dừng**, khả năng hoàn tác và bước tiếp theo chỉ khi thật sự cần chưa?

**Ghi nhớ:** Refactoring hiệu quả bắt đầu bằng chẩn đoán. Một thay đổi nhỏ có giá trị khi nó giải quyết đúng rủi ro, giữ được hợp đồng đã cam kết và tạo bằng chứng rõ ràng cho người review. Mục tiêu không phải viết lại nhiều mã nhất hay tạo thiết kế lý tưởng ngay lập tức, mà là **giảm dần chi phí thay đổi với rủi ro được kiểm soát**.
