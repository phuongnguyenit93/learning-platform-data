# Xử lý mã bị vô hiệu hóa bằng bình luận cùng lịch sử phiên bản

Một đoạn mã có thể biến mất khỏi luồng thực thi nhưng vẫn nằm ngay giữa hàm dưới dạng chú thích. Ví dụ người phát triển viết `// if (amount >= 300_000) ...` phía trên điều kiện mới `if (amount >= 500_000)` và để cả hai ở đó trong nhiều tháng. Người đọc sau này không biết đoạn bị bình luận là bản cũ đã bỏ, một thử nghiệm chưa hoàn thành, đường lui khi triển khai hay dấu hiệu quy tắc mới chưa được kiểm chứng.

Trong chương **Bình luận che vấn đề** của mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, bài học này tập trung vào **cách xử lý mã bị vô hiệu hóa bằng bình luận và sử dụng lịch sử phiên bản để truy vết khi cần**. Đây là một dạng biểu hiện của code smell *Comments* hay *Commented-out Code*: bình luận có thể đang che sự chưa rõ ràng về trách nhiệm, hợp đồng hoặc quyết định thay đổi. Mục tiêu không phải xóa mọi chú thích. Chú thích giải thích **vì sao** một quyết định bất thường tồn tại vẫn có giá trị; thứ cần xem xét là **một bản sao mã không hoạt động được lưu ngay trong source như thể nó còn thuộc thiết kế hiện hành**.

Tương tự cách chẩn đoán *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery*, chúng ta cần quan sát ngữ cảnh, đọc caller, test, lịch sử thay đổi và chỉ số phù hợp trước khi chọn sửa đổi nhỏ. Đặc biệt, **Git không thay thế việc xác minh hợp đồng nghiệp vụ**: tìm lại một đoạn mã từng tồn tại không có nghĩa nó đúng để đưa trở lại.

## 1. Nhận diện đúng mã bị vô hiệu hóa bằng bình luận

Đoạn mã bị bình luận (*commented-out code*) là những câu lệnh trông như mã có thể chạy nhưng bị đặt sau ký hiệu chú thích nên trình biên dịch/trình thông dịch thông thường không thực thi.

```ts
function calculateShippingFeeVnd(amountAfterDiscountVnd: number): number {
  // if (amountAfterDiscountVnd >= 300_000) {
  //   return 0;
  // }

  if (amountAfterDiscountVnd >= 500_000) {
    return 0;
  }
  return 30_000;
}
```

Trong ví dụ, **quy tắc đang có hiệu lực** là miễn phí giao hàng từ **500.000đ** sau giảm giá, không phải 300.000đ. Ba dòng chú thích chứa logic cũ không góp phần tính phí, nhưng có thể khiến người bảo trì tưởng hệ thống vẫn có hai ngưỡng cạnh tranh.

### Các hình thức thường gặp

| Hiện tượng | Ví dụ | Câu hỏi nên đặt |
| --- | --- | --- |
| **Code cũ được giữ lại** | `// oldFee = amount * 0.05` | Đã có commit lưu bản cũ chưa? Điều gì khiến bản cũ vẫn cần nằm ở đây? |
| **Một nhánh bị vô hiệu hóa tạm** | `// await sendEmail(order)` | Có kế hoạch khôi phục, người chịu trách nhiệm và điều kiện bật lại không? |
| **Một phép kiểm tra bị tắt** | `// if (!authorized) throw ...` | Quy tắc bảo mật hoặc hợp đồng nào đang có hiệu lực? Việc tắt đã được phê duyệt chưa? |
| **Test bị bỏ qua hoặc bị bình luận** | `// it("rejects invalid token", ...)` | Bài test còn cần không? Vì sao không chạy? Việc bỏ qua có làm mất bảo vệ hành vi? |
| **Code thử nghiệm dở dang** | `// const alternative = ...` | Đây là ý tưởng cần issue/nhánh thử nghiệm, hay chỉ là phần chưa dọn? |
| **Một khối fallback cũ** | `/* legacy retry path ... */` | Nó là phương án rollback thực tế hay chỉ là phiên bản đã lỗi thời? |

Không phải mọi chữ trong bình luận trông giống mã đều là code smell. Ví dụ tài liệu API có đoạn `// Ví dụ: createOrder({ ... })`, hoặc comment nhắc tới tên hàm trong phần lý giải thiết kế, vẫn có thể hữu ích. **Phải xét vai trò của chú thích**, không xóa theo mẫu tìm kiếm ký tự `//` hay `/* */`.

### Phân biệt bốn loại bình luận

| Loại | Vai trò | Cách xử lý thông thường |
| --- | --- | --- |
| **Giải thích ý định/ràng buộc** | Nêu lý do phải làm một điều khó hiểu, nguồn hợp đồng, quy tắc tương thích | Giữ hoặc cập nhật khi còn đúng và không lặp lại nội dung hiển nhiên của code. |
| **Tài liệu/ví dụ** | Hướng dẫn dùng API hoặc mô tả một giao thức | Giữ nếu chính xác; cập nhật và test ví dụ nếu cần. |
| **Mã bị vô hiệu hóa** | Giữ câu lệnh cũ hoặc chưa dùng dưới dạng chú thích | Xác minh lý do tồn tại; thường nên xóa khỏi source sau khi có phương án truy vết. |
| **Chỉ dẫn công cụ** | Directive mà compiler, linter, bundler, code generator hay framework hiểu theo quy ước | Kiểm tra tác động trước; **không** coi nó là mã chết chỉ vì cú pháp trông giống comment. |

Chẳng hạn `// eslint-disable-next-line`, `// @ts-expect-error`, một comment annotation mà generator đọc hoặc directive điều kiện trong một số công cụ có thể **ảnh hưởng quá trình build**. Xóa chúng có thể thay đổi kết quả kiểm tra hoặc sinh mã dù ứng dụng không trực tiếp chạy nội dung comment. Hãy nhận diện cơ chế thực tế trước khi chỉnh sửa.

## 2. Vì sao giữ mã chết trong chú thích có thể gây hại?

### 2.1. Tạo ra hai phiên bản “sự thật” ngay trong một hàm

Người đọc phải hỏi: “Vì sao bản cũ ở đây? Có cần phục hồi không? Bản mới có hoàn thiện không?”. Đó là **chi phí hiểu mã** dù code bị tắt không tiêu thụ CPU khi chạy. Nếu bình luận không ghi lý do, việc đọc source vẫn không cho biết quyết định nào hợp lệ.

### 2.2. Dễ khôi phục nhầm quy tắc đã hết hiệu lực

Một người mới có thể bỏ `//` vì thấy đường cũ đơn giản hơn, rồi vô tình đưa lại chính sách lỗi thời. Code cũ có thể đã bị thay thế vì bug, yêu cầu bảo mật, quy định hoặc ngữ nghĩa dữ liệu thay đổi; lịch sử commit giúp tìm **bối cảnh**, nhưng bản thân đoạn code cũ không chứng minh nó còn đúng.

### 2.3. Làm mờ ranh giới trách nhiệm

Một *Long Method* với nhiều khối đã tắt trở nên dài và khó đọc hơn mức cần thiết. Một *Large Class* có cả phương án cũ và mới khiến người review khó thấy trách nhiệm thật. Các comment mô tả ý đồ thay cho tên hàm rõ ràng cũng có thể che *Feature Envy* hoặc *Shotgun Surgery*. Chỉ xóa mã chết **không tự sửa được** các smell khác, nhưng giúp nhìn thấy mã đang hoạt động để điều tra chính xác.

### 2.4. Làm phát sinh hiểu nhầm trong review và tìm kiếm

Tìm `chargePayment` trong source có thể trả về cả lệnh gọi thật lẫn đoạn cũ đã tắt. Người review có thể tưởng một luồng vẫn gửi email, vẫn kiểm tra quyền hoặc có cơ chế retry, trong khi thực tế các câu lệnh ấy đã vô hiệu hóa.

### 2.5. Không tạo được cơ chế rollback đáng tin

Đặt đường cũ trong comment không tương đương cơ chế rollback. Nếu sửa một file nhưng bỏ qua migration database, cấu hình, contract với client hoặc thay đổi trong service khác, chỉ mở comment sẽ không khôi phục được hệ thống. Rollback sản phẩm cần **phiên bản triển khai, dữ liệu, tương thích giao thức, test và quy trình vận hành** phù hợp.

## 3. Lịch sử phiên bản làm được gì, và không làm được gì?

Trong một repository sử dụng Git, **nội dung đã được commit và còn có thể truy cập** thường được tìm lại qua lịch sử. Vì vậy, nhiều khối code đã bị tắt không cần tiếp tục nằm trong source chỉ để “phòng khi muốn xem lại”.

Nhưng có một điều kiện quan trọng:

> **Git chỉ lưu phần công việc đã được ghi vào lịch sử có thể truy cập.** Đoạn code mới chỉ nằm trong working tree và chưa commit **không tự động có bản sao an toàn trong lịch sử**. Lịch sử cũng có thể bị viết lại, nhánh bị xóa, hoặc dữ liệu cũ không còn được giữ theo chính sách lưu trữ.

Vì thế, lời khuyên “cứ xóa đi, Git luôn giữ mọi thứ” là **quá tuyệt đối**. Điều đúng hơn là: **đánh giá giá trị của đoạn mã, xác nhận đường truy vết đáng tin và lưu lý do thay đổi ở nơi phù hợp**.

### 3.1. Những loại thông tin có thể tra cứu từ Git

| Câu hỏi | Cách Git có thể hỗ trợ | Giới hạn |
| --- | --- | --- |
| Đoạn code từng tồn tại thế nào? | Xem nội dung file ở một commit hoặc diff giữa hai commit. | Phải biết hoặc tìm được phiên bản còn trong lịch sử. |
| Khi nào đoạn code bị xóa hay sửa? | `git log -p`, `git log -S` hoặc `git log -G` theo file/chuỗi. | Commit được squash/rebase có thể làm mất ranh giới thay đổi ban đầu. |
| Ai và vì sao đổi quy tắc? | Commit message, PR/issue liên quan và diff. | Message không phải lúc nào cũng đủ, người commit không nhất thiết là owner nghiệp vụ. |
| Có thể tái sử dụng phiên bản cũ không? | Lấy code cũ để đối chiếu/viết test. | Cần **kiểm tra lại hợp đồng hiện tại**, dependency, bảo mật và dữ liệu. |
| Có thể rollback hệ thống chỉ bằng Git không? | Git giúp lấy lại source cũ. | Không tự phục hồi schema dữ liệu, side effect, cache, event hoặc deployment. |

### 3.2. Các lệnh Git thường dùng khi điều tra

Giả sử đường dẫn minh họa của ứng dụng là `src/pricing/shipping.ts`. Những lệnh sau là **ví dụ**, không cần chạy trong bài tập chỉ để xóa vài comment; lựa chọn lệnh phụ thuộc cách quản lý repository của dự án.

```bash
# Xem các commit đã thay đổi file, kèm bản vá:
git log --oneline -- src/pricing/shipping.ts
git log -p -- src/pricing/shipping.ts

# Tìm commit làm thay đổi số lần xuất hiện của một chuỗi:
git log -S'300_000' -p -- src/pricing/shipping.ts

# Tìm các bản vá có dòng được thêm/xóa khớp regex:
git log -G'freeShipping|shippingFee' -p -- src/pricing/shipping.ts

# Xem file ở commit đã tìm được:
git show <commit-id>:src/pricing/shipping.ts

# Xem diff của một commit cụ thể:
git show --format=fuller <commit-id> -- src/pricing/shipping.ts
```

`git log -S` (pickaxe) tìm những commit **làm thay đổi số lần xuất hiện** của chuỗi tìm kiếm; nó không phải công cụ tìm mọi commit chứa chuỗi đó. `git log -G` tìm các bản vá mà **dòng thêm/xóa** khớp biểu thức chính quy. Với code bị di chuyển/đổi tên, cần bổ sung tra cứu file và commit phù hợp; `git log --follow -- <path>` có thể hỗ trợ lịch sử đổi tên của một file nhưng không thay thế hoàn toàn việc phân tích các lần di chuyển logic giữa nhiều file.

Nếu lệnh chưa cho kết quả, **không được suy rằng đoạn code chưa từng tồn tại**: chuỗi có thể đã khác, file được đổi tên, lịch sử bị rút gọn hoặc commit chưa có ở bản clone hiện tại.

### 3.3. Điều Git không thể “giữ hộ” theo cách ta dễ tưởng

- **Thay đổi chưa commit:** không thể dựa vào `git log` để khôi phục. Trước khi xóa một thử nghiệm chưa ghi nhận, xác định có cần tiếp tục công việc đó không; nếu có, dùng nhánh/commit có chủ đích, issue hoặc tài liệu thiết kế theo quy trình nhóm.
- **Nhánh và commit không còn truy cập:** lịch sử có thể thay đổi do rewrite, squash, force-push, shallow clone, retention hoặc garbage collection. `reflog` cục bộ không phải kho lưu trữ bền vững cho cả nhóm.
- **Vì sao nghiệp vụ thay đổi:** diff cho biết *cái gì*, commit/PR có thể gợi ý *vì sao*; đôi khi vẫn cần đặc tả, quyết định kiến trúc hoặc trao đổi với owner.
- **Bảo toàn hành vi của code hiện tại:** xem lại bản cũ không thay thế unit test, integration test, kiểm tra ranh giới và quan sát hệ thống.

Đừng trộn hai mục đích: **giữ tri thức về lý do quyết định** và **giữ nguyên mã có thể thực thi**. Tri thức nên được viết trong comment ngắn nói *vì sao*, issue/PR/ADR hoặc tài liệu hợp đồng; Git là nơi tốt để xem sự thay đổi cụ thể đã được commit.

## 4. Ca thực tế: ngưỡng miễn phí giao hàng được đổi

Giả sử một cửa hàng từng miễn phí giao hàng từ 300.000đ. Sau một quyết định sản phẩm đã được phê duyệt, chính sách hiện hành là **miễn phí vận chuyển khi số tiền sau giảm giá từ 500.000đ trở lên**; nếu thấp hơn, phí là 30.000đ.

### 4.1. Trạng thái ban đầu: mã cũ đang nằm trong comment

```ts
type Cart = Readonly<{
  subtotalVnd: number;
  discountVnd: number;
}>;

function quoteShippingFeeVnd(cart: Cart): number {
  const afterDiscountVnd =
    Math.max(0, cart.subtotalVnd - cart.discountVnd);

  // Chính sách cũ. Có thể cần mở lại sau này?
  // if (afterDiscountVnd >= 300_000) {
  //   return 0;
  // }
  // return 30_000;

  if (afterDiscountVnd >= 500_000) {
    return 0;
  }
  return 30_000;
}
```

Đây không phải một hàm đang “có hai chính sách”. **Chỉ một điều kiện 500.000đ đang chạy**. Đoạn `300_000` đã tắt, nên lời gọi với `afterDiscountVnd = 350_000` trả `30_000`.

Từ quan sát này, cần kiểm tra ít nhất:

1. Chính sách 500.000đ thực sự đã có hiệu lực chưa, hay một bản thử nghiệm chưa được phê duyệt?
2. Đã có test cho giá trị **dưới, đúng bằng và trên ngưỡng** chưa?
3. Đoạn 300.000đ đã được commit ở phiên bản cũ chưa? Có PR/issue giải thích thay đổi không?
4. Bình luận “có thể cần mở lại” có người sở hữu, thời điểm và điều kiện cụ thể không?
5. Có phần khác của hệ thống, chẳng hạn báo giá web/mobile hoặc job đối soát, vẫn dùng ngưỡng cũ không?

Nếu hợp đồng đã xác nhận và lịch sử đã có bản cũ, giữ các dòng bị tắt ngay trong source thường **không làm tăng sự an toàn**.

### 4.2. Tạo mốc kiểm thử cho hành vi hiện hành

Trước khi dọn comment, dùng một vài **characterization tests** cho hành vi đang chạy và **acceptance tests** cho chính sách đã được phê duyệt. Khi hai loại test mâu thuẫn, cần xác định đây là lỗi hiện có hay thay đổi yêu cầu; không tự đổi ngưỡng trong PR dọn mã.

Ví dụ Vitest (giả sử hàm được export từ module `shipping`):

```ts
import { describe, expect, it } from "vitest";
import { quoteShippingFeeVnd } from "./shipping";

describe("shipping fee theo chính sách hiện hành", () => {
  it("thu phí khi chưa đạt ngưỡng sau giảm giá", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 400_000,
      discountVnd: 50_000,
    })).toBe(30_000); // 350.000 < 500.000
  });

  it("miễn phí ngay tại ngưỡng 500.000đ", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 550_000,
      discountVnd: 50_000,
    })).toBe(0);
  });

  it("bảo toàn hai phía của ranh giới", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 499_999,
      discountVnd: 0,
    })).toBe(30_000);

    expect(quoteShippingFeeVnd({
      subtotalVnd: 500_001,
      discountVnd: 0,
    })).toBe(0);
  });

  it("không tính số tiền sau giảm giá thành âm", () => {
    expect(quoteShippingFeeVnd({
      subtotalVnd: 100_000,
      discountVnd: 150_000,
    })).toBe(30_000);
  });
});
```

Lưu ý: bài toán giả định `subtotalVnd` và `discountVnd` là số nguyên VND, đã được kiểm tra miền hợp lệ ở ranh giới. Việc clamp số tiền sau giảm về 0 là **hành vi đang có của ví dụ**; nếu thay thành logic báo lỗi coupon vượt hạn mức thì đó là thay đổi hợp đồng khác, không phải thao tác dọn comment.

### 4.3. Sau khi xác minh: xóa mã bị tắt, giữ lời giải thích có ích

```ts
function quoteShippingFeeVnd(cart: Cart): number {
  const afterDiscountVnd =
    Math.max(0, cart.subtotalVnd - cart.discountVnd);

  // Ngưỡng được xét trên giá sau giảm, không phải subtotal.
  // Theo chính sách giao hàng hiện hành của cửa hàng.
  if (afterDiscountVnd >= 500_000) {
    return 0;
  }
  return 30_000;
}
```

Các dòng bị vô hiệu hóa không còn. Comment còn lại giải thích **lựa chọn dễ nhầm**: vì sao so ngưỡng trên giá sau giảm. Nếu code và tên đã đủ rõ, một phần comment cũng có thể bỏ; đừng giữ comment chỉ để thuật lại từng câu lệnh.

**Kết quả dự kiến của bước dọn này:** mã đang thực thi **không thay đổi**, nên output và tác dụng phụ quan sát được phải giữ nguyên. Test còn giúp tránh trường hợp vô tình sửa `>=` thành `>`, nhầm biến `subtotalVnd` hoặc bỏ `Math.max` trong lúc biên tập.

Nếu thay đổi chỉ xóa các dòng comment thông thường, runtime không thực thi chúng; nhưng vẫn cần kiểm tra xem chúng có phải **directive có ý nghĩa với công cụ** hoặc **nội dung được parser/generator khai thác** hay không. Đó là lý do quyết định xóa cần dựa vào context, không chỉ tìm chuỗi.

### 4.4. Đối chiếu diff, để lịch sử lưu mã cũ

Sau khi thay đổi, diff lý tưởng sẽ cho thấy **chỉ xóa các dòng mã đã bị tắt**, hoặc bổ sung một comment lý do ngắn gọn; không đổi biểu thức tính phí.

Một commit/PR rõ ràng có thể ghi:

> Dọn mã ngưỡng giao hàng 300.000đ đã vô hiệu hóa; giữ chính sách 500.000đ đã được xác nhận. Test biên 499.999đ, 500.000đ và 500.001đ vẫn đạt. Tham chiếu quyết định sản phẩm liên quan nếu có.

Trong ví dụ này không có mã issue cụ thể, nên **không nên bịa ID**. Nếu nhóm đã có ticket hoặc quyết định kiến trúc, liên kết thật đến tài liệu đó giúp người sau tìm được *lý do*. Lịch sử Git giúp khôi phục *nội dung code* khi cần điều tra.

## 5. Quy trình xử lý theo từng trạng thái của mã bị tắt

Không có một thao tác đúng cho mọi bình luận chứa code. Có thể phân loại:

| Trạng thái sau khi điều tra | Hành động phù hợp | Bằng chứng cần có |
| --- | --- | --- |
| **Mã cũ đã thay thế, không còn được gọi** | Xóa đoạn bị bình luận; giữ test và lý do ở nơi phù hợp | Hợp đồng hiện hành, lịch sử đã commit (nếu có), diff nhỏ, test. |
| **Ý tưởng thử nghiệm chưa có kế hoạch** | Đưa ra khỏi luồng mã đang bảo trì; nếu còn giá trị, ghi trong issue/đề xuất hoặc nhánh thử nghiệm theo quy trình | Owner, mục tiêu, cơ sở giữ lại, khả năng truy xuất. |
| **Tạm tắt do sự cố đang điều tra** | Xác định ticket, owner, thời hạn và điều kiện xử lý; có thể cần khắc phục/khôi phục theo kế hoạch | Phân tích sự cố, test, tác động triển khai, cơ chế an toàn tạm thời. |
| **Tính năng cần bật/tắt ở runtime** | Dùng feature flag/config có cơ chế kiểm soát thay vì comment/uncomment source | Mặc định an toàn, owner, thời điểm xóa flag, test cả nhánh cần thiết. |
| **Lựa chọn thay thế có chủ đích** | Dùng abstraction/strategy có hợp đồng và test nếu cần tồn tại song song thực sự | Hai cách triển khai có mục đích riêng, tiêu chí chọn, test. |
| **Comment directive/documentation/example** | Giữ và cập nhật nếu hợp lệ; không xóa như mã chết | Biết công cụ hoặc người dùng nào phụ thuộc vào nó. |
| **Mã có dấu hiệu bí mật hoặc lỗ hổng** | Xử lý theo quy trình bảo mật; không chỉ xóa comment | Kiểm tra lộ lọt, thay/thu hồi credentials, lịch sử và các bản sao liên quan. |

### 5.1. Nếu chưa commit đoạn mã bị tắt thì sao?

Đừng mặc định xóa và nói “đã có Git”. Hãy xác định đoạn code là **thử nghiệm cần tiếp tục**, **ý tưởng chỉ cần mô tả** hay **mã không có giá trị**:

- Nếu thử nghiệm cần giữ để tiếp tục phát triển, dùng nhánh hoặc commit có chủ đích theo quy ước nhóm, với test và thông tin trạng thái rõ. Không nhất thiết đưa thử nghiệm chưa hoàn thiện vào nhánh chính.
- Nếu chỉ cần nhớ *vấn đề cần giải quyết*, issue có mục tiêu và điều kiện nghiệm thu tốt hơn việc để một nửa hàm trong comment.
- Nếu mã thực sự không còn cần và không có lý do phải bảo tồn, có thể xóa sau khi kiểm tra ngữ cảnh; **không cần commit code chết chỉ để có chỗ lưu**.

Một công cụ quản lý phiên bản hỗ trợ truy vết công việc đã ghi nhận, nhưng **không thay thế quyết định quản lý công việc chưa hoàn tất**.

### 5.2. Feature flag khác với code bị comment

```ts
// Không nên bật tính năng bằng cách sửa và triển khai lại comment:
// await notificationService.sendOrderConfirmation(order);
```

Nếu tính năng cần được bật/tắt trong quá trình rollout, có thể tồn tại một cờ cấu hình có hợp đồng:

```ts
if (flags.sendOrderConfirmation) {
  await notificationService.sendOrderConfirmation(order);
}
```

Nhưng **feature flag không tự động là giải pháp tốt**: nó tạo thêm nhánh cần kiểm thử, yêu cầu mặc định an toàn, đồng bộ cấu hình và kế hoạch gỡ khi rollout xong. Với một đường cũ đã hoàn toàn không còn nhu cầu, **xóa code** thường đơn giản hơn tạo flag vĩnh viễn.

Đặc biệt nếu thao tác liên quan thanh toán, quyền truy cập hoặc giao dịch, cờ cần được đặt ở đúng ranh giới nghiệp vụ và kiểm soát rủi ro. Không dùng feature flag để lách xác thực hoặc chuyển trạng thái trái quy định.

## 6. Trường hợp nhạy cảm: mã bị tắt đang che một lỗi

Xét đoạn sau trong một API:

```ts
async function updateProfile(
  actorId: string,
  profileOwnerId: string,
  changes: ProfileChanges
): Promise<void> {
  // if (actorId !== profileOwnerId) {
  //   throw new Error("Forbidden");
  // }

  await profiles.update(profileOwnerId, changes);
}
```

Một điều kiện kiểm tra quyền được để trong comment **là tín hiệu nguy cơ cần xác minh khẩn cấp**, nhưng không đủ căn cứ để kết luận chỉ cần bỏ comment là sửa đúng. Có thể API đã sử dụng một middleware ủy quyền đáng tin ở tầng khác; cũng có thể việc bỏ guard đã tạo lỗ hổng. Cần truy vết:

1. Caller và middleware nào xác thực/ủy quyền? Kiểm tra này áp dụng cho mọi đường gọi, bao gồm job, test và đường nội bộ hay không?
2. Có role admin, ủy quyền thay mặt, tenant hoặc exception hợp lệ nào khiến điều kiện `actorId !== profileOwnerId` chưa đủ chính xác?
3. Lịch sử và ticket giải thích guard bị tắt vì lý do gì?
4. Có test bảo mật/integration cho truy cập được phép và bị từ chối không?
5. Ai có thẩm quyền xác nhận chính sách truy cập hiện hành?

**Không xóa dấu vết rồi coi lỗi đã hết; cũng không khôi phục nguyên xi guard cũ khi chưa biết contract.** Nếu phát hiện thiếu ủy quyền, phải xử lý như **bug/security fix** với kiểm thử và đánh giá tác động phù hợp, tách khỏi việc dọn comment. Đây là ví dụ điển hình cho nguyên tắc **code smell là dấu hiệu để điều tra, không phải chẩn đoán tự động**.

### Comment chứa secret cần xử lý riêng

Nếu có khóa API, mật khẩu hay token trong một đoạn code bị bình luận, chỉ xóa dòng đó ở commit mới **không làm bí mật biến mất khỏi những commit trước hoặc bản clone đã tồn tại**. Phải áp dụng quy trình quản lý sự cố của tổ chức, bao gồm thu hồi/đổi thông tin xác thực và xử lý các bản sao/lịch sử khi cần. **Không đưa bí mật vào tài liệu bài học, commit message hoặc ticket công khai**.

## 7. Nên lưu điều gì trong comment, Git, issue và test?

Một thiết kế dễ bảo trì thường không có nhiều đoạn code bị tắt, nhưng vẫn cần giữ tri thức đúng chỗ:

| Thông tin cần giữ | Vị trí thích hợp | Vì sao? |
| --- | --- | --- |
| **Mã trước đây đã được commit** | Git history/diff | Có thể truy lại chính xác thay đổi theo phiên bản khi lịch sử còn truy cập. |
| **Lý do của quy tắc hiện tại** | Comment ngắn, mô tả hợp đồng, ADR hoặc tài liệu gần mã | Giúp người đọc hiểu *vì sao*, không phải đoán từ đoạn code cũ. |
| **Việc còn cần làm** | Issue/ticket có owner và điều kiện hoàn thành | Theo dõi công việc tốt hơn một TODO mơ hồ. |
| **Hành vi hiện hành** | Unit/integration/contract tests | Phát hiện sai khác khi refactor. |
| **Quy trình rollback** | Runbook, quy trình triển khai và kế hoạch dữ liệu | Rollback cần nhiều thứ hơn mã nguồn cũ. |
| **Thí nghiệm chưa hoàn thành** | Nhánh, commit thử nghiệm, tài liệu nghiên cứu theo quy ước | Tránh khiến code đang được bảo trì hiểu nhầm là có một đường thực thi nữa. |

### Bình luận tốt nói về lý do, không chép lại lệnh

Ví dụ ít hữu ích:

```ts
// Nếu số tiền lớn hơn hoặc bằng 500.000 thì miễn phí.
if (afterDiscountVnd >= 500_000) return 0;
```

Comment chỉ lặp lại biểu thức. Nếu 500.000đ là con số nghiệp vụ quan trọng, **tên hằng số** cũng giúp:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 500_000;

// Dùng giá sau giảm: coupon có thể làm đơn xuống dưới ngưỡng.
if (afterDiscountVnd >= FREE_SHIPPING_THRESHOLD_VND) {
  return 0;
}
```

Ví dụ này tách hai việc:

- **Tên hằng** nói rõ con số đại diện cho cái gì.
- **Comment** giải thích vì sao dùng giá sau giảm thay vì tổng tiền hàng.

Nếu con số thay đổi theo merchant hoặc thời gian, có thể cần chính sách cấu hình có nguồn dữ liệu chính xác hơn hằng số toàn cục. Đó là một quyết định thiết kế nghiệp vụ khác, không tự động kéo vào PR xóa mã comment.

### TODO khi nào có ích?

```ts
// TODO: thay chiến lược retry sau khi hoàn tất đánh giá sự cố.
// Theo dõi tại issue thực của nhóm, với owner và điều kiện nghiệm thu.
```

TODO có thể giúp liên kết một điểm code đến việc chưa làm, nhưng chỉ có giá trị khi **có đường theo dõi thực và người chịu trách nhiệm**. Một TODO “fix later” tồn tại nhiều năm mà không ai biết *later* là khi nào cũng có thể che trì hoãn giải quyết vấn đề.

## 8. Gắn việc dọn comment với các code smell khác

Các khối bị tắt có thể khiến một hàm hay lớp có vẻ phức tạp, nhưng đôi khi chúng che một cấu trúc kém rõ ràng đang hoạt động:

| Smell liên quan | Mối liên hệ với commented-out code | Hướng chẩn đoán |
| --- | --- | --- |
| **Long Method** | Nhiều bản thử cũ làm hàm dài và che luồng chạy hiện tại. | Loại trừ mã đã tắt khỏi phân tích hành vi; làm rõ khối đang chạy và cân nhắc Extract Function nếu có trách nhiệm riêng. |
| **Large Class** | Lớp chứa các method cũ bị tắt, lẫn với nhiều chức năng đang vận hành. | Xác định API/thành phần thật sự còn dùng; kiểm tra ranh giới trách nhiệm trước khi Extract Class. |
| **Duplicate Code** | Một bản code bị tắt và bản đang chạy có thể giống nhau, gây nhiễu khi tìm clone. | Phân biệt bản sao lịch sử với logic đang được thực thi ở nhiều nơi; chỉ chia sẻ khi cùng trách nhiệm. |
| **Feature Envy** | Comment giải thích cách truy cập sâu vào dữ liệu lớp khác có thể che việc hành vi đặt sai chỗ. | Đọc code đang chạy, owner dữ liệu và bất biến; không chỉ xóa comment. |
| **Shotgun Surgery** | Một quy tắc từng được chỉnh ở nhiều file, còn vài bản cũ trong comment. | Tìm các *đường đang hoạt động* cùng biểu diễn chính sách, xem lịch sử bug và cân nhắc tập trung trách nhiệm. |

Mục tiêu là **làm rõ thực tế hệ thống đang làm gì**, sau đó mới chọn kỹ thuật sửa cấu trúc phù hợp. Xóa comment không phải bằng chứng rằng phần code còn lại đã có thiết kế tốt.

## 9. Quy trình ra quyết định an toàn

```mermaid
flowchart TD
    A["Phát hiện đoạn code bị comment"] --> B["Phân loại: mã chết, directive, tài liệu hay đường tạm?"]
    B --> C{"Có ảnh hưởng build/tool hoặc đang được dùng theo quy ước?"}
    C -- "Có" --> D["Giữ hoặc chỉnh theo hợp đồng công cụ"]
    C -- "Không" --> E["Xác minh hành vi và chính sách đang có hiệu lực"]
    E --> F["Đọc caller, test và lịch sử phiên bản"]
    F --> G{"Đã có quyết định về đoạn bị tắt?"}
    G -- "Chưa" --> H["Làm rõ owner, ticket, rủi ro và điều kiện xử lý"]
    H --> F
    G -- "Có, bỏ hẳn" --> I["Đảm bảo test; xóa code bị tắt"]
    G -- "Cần vận hành song song" --> J["Thiết kế flag/strategy có hợp đồng và test"]
    I --> K["Read diff, test, xác nhận không đổi hành vi"]
    J --> K
    K --> L["Ghi lý do ở commit/PR, dừng khi đủ"]
```

### Một checklist làm việc ngắn gọn

1. **Quan sát:** chỉ rõ đoạn code nào đã bị tắt và đoạn nào vẫn chạy. Đừng suy ra từ comment rằng hệ thống có một cơ chế dự phòng hoạt động.
2. **Phân loại:** xác định nó là code cũ, thử nghiệm, directive, tài liệu, nhánh đang chờ hay dấu hiệu sự cố.
3. **Kiểm chứng bối cảnh:** xem caller, hợp đồng, lịch sử commit/PR, chính sách hiện tại và người sở hữu.
4. **Bảo vệ hành vi:** thêm test ở mức phù hợp cho kết quả, nhánh lỗi, điều kiện biên và side effect. Với thao tác đọc/ghi, cần integration tests khi thiết yếu.
5. **Chọn thay đổi tối thiểu:** nếu mã cũ không cần nữa, xóa comment; nếu lý do quan trọng, lưu lời giải thích chứ không lưu implementation đã tắt; nếu feature cần tồn tại, dùng cơ chế kiểm soát có thiết kế.
6. **Read diff và thử nghiệm:** so diff để tránh thay đổi code đang chạy. Kiểm tra build/lint/test và contract cần thiết theo quy trình dự án.
7. **Ghi lịch sử đúng chỗ:** commit/PR nói rõ ý định, các test đã chạy và liên kết tài liệu thật nếu có.
8. **Dừng đúng lúc:** đừng nhân tiện đổi quy tắc, sửa formatting cả file, tách nhiều service hoặc tạo framework feature flag khi mục tiêu chỉ là dọn mã đã tắt.

Việc chạy bao nhiêu loại test tùy mức rủi ro: xóa một comment thông thường ở helper thuần khác với dọn đoạn code quanh xác thực người dùng, thanh toán, xử lý migration hoặc compiler directive.

## 10. Tình huống khi không nên xóa ngay

**Comment có giá trị để giải thích một tương thích bất thường.** Ví dụ một client cũ đòi dữ liệu theo thứ tự không tự nhiên; có thể cần comment ngắn kèm nguồn contract. Nhưng không cần giữ một bản implementation cũ đã bị tắt.

**Directive được công cụ nhận diện.** Một chỉ dẫn kiểm tra kiểu, annotation cho generator hoặc lệnh pragma đặt trong comment có thể làm build thay đổi. Đọc tài liệu công cụ/hợp đồng đang dùng trước khi sửa.

**Mã trong tài liệu hoặc bài kiểm thử về lỗi.** Một code block được hiển thị có chủ đích để minh họa trường hợp sai không phải “mã chết”; nó là dữ liệu/tài liệu.

**Đang xử lý incident có đường tạm quan trọng.** Khi việc khôi phục đang có owner, quy trình khẩn cấp và thời điểm cụ thể, đừng tự xóa dấu vết trước khi phối hợp. Tuy nhiên, comment không được coi là cơ chế rollback sản phẩm an toàn; cần tiến tới kế hoạch kiểm soát đáng tin cậy.

**Chưa biết mã cũ có được commit hay chưa.** Trước khi xóa, làm rõ công việc dở dang có cần lưu có chủ đích không. Không giả định mọi thứ tự động nằm trong Git.

**Đoạn bị tắt gợi ý lỗi nghiêm trọng.** Xác thực, kiểm tra giới hạn tiền, bảo vệ dữ liệu hoặc xử lý lỗi bị comment cần điều tra sớm và có owner. Xóa dòng comment mà không giải quyết vấn đề chức năng/bảo mật không phải một sửa lỗi có ý nghĩa.

## 11. Bài tập thực hành: gỡ code cũ mà không đổi hợp đồng

Một service tính phí xử lý đơn:

```ts
type Checkout = Readonly<{
  payableVnd: number;
  customerTier: "regular" | "gold";
}>;

function calculateHandlingFeeVnd(checkout: Checkout): number {
  // Chiến dịch cũ:
  // if (checkout.customerTier === "gold") {
  //   return 0;
  // }

  const baseFeeVnd = checkout.payableVnd < 100_000
    ? 10_000
    : 5_000;

  return baseFeeVnd;
}
```

Theo đặc tả giả định hiện hành, **phí xử lý không phụ thuộc hạng hội viên**. Đơn dưới 100.000đ chịu phí 10.000đ; đơn từ 100.000đ trở lên chịu phí 5.000đ.

**Câu hỏi 1:** Code nào đang thực thi? Người mua `gold` với số tiền 80.000đ hiện trả phí bao nhiêu?

**Câu hỏi 2:** Nếu đoạn campaign cũ đã được commit, cần giữ nó dưới dạng comment không? Nếu chưa từng commit và vẫn có một chiến dịch mới dự kiến ra mắt, phải tìm hiểu điều gì?

**Câu hỏi 3:** Hãy mô tả một bản diff dọn code tối thiểu và các test hành vi cần có. Có nên đổi `< 100_000` thành `<= 100_000` trong cùng bước không?

**Câu hỏi 4:** Nếu business xác nhận chính sách miễn phí cho `gold` **vẫn phải có hiệu lực**, thao tác phù hợp là “xóa comment” hay phải xử lý như một lỗi chức năng?

### Lời giải tham khảo

**Câu 1:** Nhánh `gold` đã tắt; code hiện chạy điều kiện theo `payableVnd`. Với 80.000đ, phí là **10.000đ** dù `customerTier` là `gold`.

**Câu 2:** Nếu campaign cũ không còn hiệu lực, xóa khối đã bị tắt sau khi xác nhận lịch sử và hợp đồng hiện tại. Nếu còn kế hoạch sản phẩm, chuyển yêu cầu, mốc triển khai, owner và điều kiện nghiệm thu vào công cụ theo dõi; không giữ nhiều tháng một nhánh chưa được kiểm chứng trong comment.

**Câu 3:** Giữ nguyên phần đang thực thi:

```ts
function calculateHandlingFeeVnd(checkout: Checkout): number {
  const baseFeeVnd = checkout.payableVnd < 100_000
    ? 10_000
    : 5_000;
  return baseFeeVnd;
}
```

Test đơn giản:

```ts
import { expect, it } from "vitest";
import { calculateHandlingFeeVnd } from "./handling-fee";

it("không áp dụng chiến dịch gold cũ", () => {
  expect(calculateHandlingFeeVnd({
    payableVnd: 80_000,
    customerTier: "gold",
  })).toBe(10_000);
});

it("giữ giá trị ngay hai phía và đúng tại ngưỡng", () => {
  for (const [payableVnd, expectedFeeVnd] of [
    [99_999, 10_000],
    [100_000, 5_000],
    [100_001, 5_000],
  ]) {
    expect(calculateHandlingFeeVnd({
      payableVnd,
      customerTier: "regular",
    })).toBe(expectedFeeVnd);
  }
});
```

Ví dụ giả định hàm được export từ module `handling-fee` và dữ liệu đầu vào là số nguyên VND hợp lệ. Đổi `<` thành `<=` sẽ làm trường hợp **100.000đ** chuyển từ 5.000đ sang 10.000đ, nên đó là **thay đổi hành vi**, không phải dọn comment.

**Câu 4:** Nếu miễn phí cho `gold` vẫn là yêu cầu hiện hành, việc nhánh bị tắt có thể là bug. Phải xác nhận đặc tả và tác động, xây acceptance test cho khách `gold`, sửa hành vi, kiểm tra hệ thống và ghi rõ thay đổi. **Không gộp việc xử lý lỗi nghiệp vụ vào một commit chỉ nói “xóa comment”**.

### Bài tự kiểm tra

Hãy xem lại một đoạn code thực tế mà nhóm đang bảo trì (không cần gửi dữ liệu bí mật). Phân loại từng comment dài hơn một dòng: *giải thích lý do*, *tài liệu*, *directive* hay *mã đã tắt*. Với mỗi khối mã đã tắt, ghi:

- Lý do ban đầu (đã xác nhận hay mới phỏng đoán).
- Hợp đồng hiện hành và test bảo vệ.
- Lịch sử có thể truy vết được hay chưa.
- Ai chịu trách nhiệm quyết định xóa, giữ hoặc đưa thành tính năng thật.
- Bước nhỏ nhất có thể review và cách xác nhận không đổi hành vi.

Nếu không thể trả lời những điểm cốt lõi, hãy tiếp tục điều tra thay vì xóa hàng loạt bằng một thao tác tìm-thay.

## 12. Checklist review khi xóa mã bị bình luận

1. **Đây thực sự là mã bị vô hiệu hóa?** Có phải directive, tài liệu, ví dụ hoặc dữ liệu mà công cụ khác đọc không?
2. **Hành vi đang chạy đã rõ chưa?** Biết đường nào có hiệu lực và đường nào chỉ tồn tại trong comment?
3. **Quy tắc nghiệp vụ hiện hành được ai xác nhận?** Có sai khác giữa bản code cũ, code mới và đặc tả không?
4. **Mã cũ đã được commit và có thể truy xuất chưa?** Có đang nhầm Git history với thay đổi chưa commit không?
5. **Có lý do quan trọng cần giữ ở dạng tri thức không?** Nên đặt nó trong comment giải thích, issue, PR hay ADR thay vì giữ code đã tắt?
6. **Có rủi ro bảo mật hay vận hành nào cần xử lý riêng không?** Guard, token, migration, event, retry hoặc rollback?
7. **Test đang bảo vệ đúng hành vi chưa?** Kết quả, biên, lỗi, side effect và các caller quan trọng?
8. **Diff có thực sự tối thiểu không?** Có vô tình đổi điều kiện, cách làm tròn, thứ tự gọi hoặc schema trong khi xóa comment?
9. **Có cơ chế bật/tắt hợp lệ nếu cần không?** Feature flag có owner và kế hoạch xóa hay chỉ được thêm để giữ code cũ?
10. **Lịch sử thay đổi có đủ ngữ cảnh không?** Commit/PR mô tả lý do, bằng chứng test và nguồn quyết định khi có.
11. **Đã biết khi nào dừng chưa?** Không cần chỉnh lại cả kiến trúc nếu mục tiêu chỉ là làm rõ source bằng một bước dọn có kiểm chứng.

**Kết luận:** Mã bị vô hiệu hóa bằng bình luận thường là một **dấu vết chưa được giải quyết**, không phải một cách quản lý phiên bản hay rollback đáng tin. Để xử lý an toàn, hãy phân loại đúng vai trò của comment, xác nhận hợp đồng đang có hiệu lực, dùng **lịch sử Git cho phần code đã ghi nhận** và dùng **test để bảo vệ hành vi**. Xóa mã lỗi thời khi có đủ bằng chứng, giữ lời giải thích có ích, và chuyển những yêu cầu còn sống sang cơ chế quản lý công việc hoặc tính năng phù hợp. Refactoring tốt làm mã hiện hành dễ hiểu hơn **mà không biến một lần dọn comment thành thay đổi nghiệp vụ ngoài ý muốn**.
