# Phát hiện bình luận lỗi thời hoặc mâu thuẫn hành vi thực tế

Trong quá trình bảo trì, một bình luận (*comment*) có thể trở nên nguy hiểm không phải vì nó dài, mà vì **người đọc tin rằng nó mô tả đúng mã nguồn trong khi hành vi thực tế đã khác**. Ví dụ, dòng chú thích nói "đơn hàng trên 50 USD luôn được miễn phí vận chuyển", nhưng mã chỉ miễn phí với đơn nội địa dùng giao hàng tiêu chuẩn từ 75 USD. Một developer sửa theo chú thích có thể làm lệch chính sách hiện hành; một reviewer chỉ nhìn mã mà xóa chú thích cũng có thể bỏ sót lỗi nghiệp vụ đang tồn tại.

Bài học thuộc chương **Bình luận che vấn đề** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Module rèn năng lực nhận diện những code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, kiểm chứng bằng **ngữ cảnh, test và chỉ số**, rồi chọn refactoring phù hợp. Ở bài này, mục tiêu là **phát hiện bình luận lỗi thời, thiếu chính xác hoặc mâu thuẫn với hành vi quan sát được**; thu thập bằng chứng để xác định liệu nên cập nhật bình luận, tổ chức lại code hay sửa một bug nghiệp vụ.

## 1. Vì sao bình luận có thể che giấu vấn đề?

Bình luận có giá trị khi giải thích **lý do, giới hạn, điều kiện khó suy ra từ mã** hoặc một quyết định cần duy trì. Nhưng bình luận là **văn bản riêng biệt với câu lệnh được thực thi**. Phần lớn compiler và runtime không kiểm tra bình luận có còn đúng hay không. Nếu logic đổi mà bình luận không được cập nhật, ta có hai lời giải thích cạnh tranh: **mã chạy theo một cách; văn bản khẳng định cách khác**.

Một số hậu quả dễ gặp:

- **Định hướng sai khi sửa lỗi:** người đọc dựa vào câu mô tả cũ và đưa ra thay đổi không đúng yêu cầu hiện hành.
- **Review bỏ sót rủi ro:** reviewer thấy "đã kiểm tra quyền" hoặc "không ghi dữ liệu" rồi ít kiểm tra đường chạy thực tế.
- **Test sai kỳ vọng:** người viết test lấy chú thích làm đặc tả, trong khi chú thích chưa được kiểm chứng.
- **Tri thức bị phân tán:** quy tắc nằm trong comment ở một nơi, trong điều kiện và hằng số ở nhiều nơi khác; dễ dẫn đến Duplicate Code hoặc Shotgun Surgery khi chính sách đổi.
- **Nợ kỹ thuật tích lũy:** người mới phải mất công tìm xem comment, code, test, tài liệu API và yêu cầu nào mới đáng tin.

**Điểm quan trọng:** "bình luận mâu thuẫn với mã" chưa đủ để kết luận **bình luận sai**. Code cũng có thể chứa bug, còn comment lưu lại yêu cầu đúng. Cần xác định nguồn đặc tả/hợp đồng có thẩm quyền trước khi sửa hành vi.

## 2. Các loại bình luận thường trở nên sai lệch

| Dạng | Dấu hiệu | Rủi ro | Hướng kiểm chứng |
| --- | --- | --- | --- |
| **Mô tả kết quả đã lỗi thời** | "Trả `null` nếu không tìm thấy" nhưng hàm `throw` | Caller xử lý lỗi sai | Đọc đường return/throw, test và hợp đồng API |
| **Mô tả điều kiện sai** | "Mọi đơn VIP được miễn phí" nhưng code có ngưỡng, vùng hoặc thời điểm | Áp dụng nhầm chính sách | Lập bảng quyết định, chạy test biên và xem yêu cầu |
| **Khẳng định về tác dụng phụ sai** | "Chỉ đọc dữ liệu" nhưng gọi `save` hoặc `publish` | Làm sai thứ tự giao dịch hoặc tính an toàn | Truy vết lời gọi, mock/spy và kiểm thử tích hợp |
| **Nhận xét về hiệu năng không còn đúng** | "O(1)" nhưng giờ phải duyệt danh sách | Đưa ra quyết định tối ưu sai | Xác định thuật toán, profiler/benchmark trên tải thực |
| **Mô tả phạm vi đồng thời sai** | "Thread-safe" nhưng dùng trạng thái mutable không đồng bộ | Race condition, mất cập nhật | Phân tích đồng thời, chạy thử tải và test cạnh tranh |
| **TODO/FIXME mất ngữ cảnh** | "Tạm thời" tồn tại nhiều năm, không có điều kiện kết thúc | Che giấu vấn đề chưa được quản lý | Kiểm tra lịch sử, issue và chủ sở hữu |
| **Tài liệu API/JSDoc không khớp** | `@returns`, `@throws`, ví dụ usage khác triển khai | Consumer tích hợp sai | So sánh public contract, test và phiên bản đã phát hành |
| **Bình luận mô tả code theo từng dòng** | "`i++` // tăng i lên một" | Gây nhiễu, dễ lỗi thời khi đổi code | Xem có thể xóa nếu bản thân code đã rõ không |

Một codebase có thể chứa nhiều loại trên cùng lúc. Hãy ưu tiên bình luận liên quan đến **hợp đồng công khai, phân quyền, thanh toán, dữ liệu, tác dụng phụ và các điều kiện lỗi** vì hậu quả của hiểu nhầm có thể cao.

### 2.1. Bình luận mô tả *cái gì* dễ bị lỗi thời

Ví dụ:

~~~ts
// Trả về null nếu không tìm thấy khách hàng.
function loadCustomer(id: string): Customer {
  const customer = customerStore.get(id);
  if (!customer) {
    throw new Error("Customer not found");
  }
  return customer;
}
~~~

Bình luận và kiểu trả về cùng logic không khớp. **Trước khi sửa**, cần xác nhận hợp đồng hiện hành là throw hay trả `null`. Đối với một hàm nội bộ đã được mọi caller xử lý lỗi bằng `try/catch`, cập nhật bình luận theo hành vi đã xác nhận có thể đủ. Đối với public API đã cam kết trả `null`, code có thể đang vi phạm hợp đồng và cần một bug fix riêng.

### 2.2. Bình luận nói một điều, điều kiện làm điều khác

~~~ts
// Khuyến mại này áp dụng với mọi khách VIP.
if (customer.tier === "vip" && order.subtotalCents >= 10_000) {
  applyVipDiscount(order);
}
~~~

Câu "mọi khách VIP" bỏ qua ngưỡng 10.000 cent. Hãy kiểm tra liệu đây là **điều kiện được thêm có chủ đích** hay **code chặn sai nhóm khách**. Đừng tự động xóa ngưỡng hoặc chỉ sửa chú thích trước khi biết chính sách hiện hành.

### 2.3. Bình luận về tác dụng phụ sai đặc biệt nguy hiểm

~~~ts
// Chỉ kiểm tra đơn, không làm thay đổi dữ liệu.
async function checkOrder(order: Order): Promise<boolean> {
  if (!order.valid) return false;
  await repository.markChecked(order.id);
  return true;
}
~~~

Tên `checkOrder` và bình luận cùng ngụ ý hàm thuần kiểm tra, nhưng hàm ghi trạng thái. Đây có thể là vấn đề **đặt tên, tách truy vấn khỏi thay đổi trạng thái** hoặc **mô tả sai**. Cần xác định việc ghi dữ liệu có thuộc hợp đồng không; nếu không, phải xem đó là bug, không chỉ "dọn comment".

Các kiểu `Customer`, `Order`, `customerStore`, `repository` ở những ví dụ ngắn trên chỉ là ngữ cảnh minh họa; một hệ thống thật cần khai báo và kiểm thử theo cấu trúc thực tế của nó.

## 3. Nguyên nhân khiến comment "trôi" khỏi thực tế

**Comment drift** là hiện tượng bình luận dần không còn mô tả đúng mã hoặc hợp đồng quanh nó. Nguyên nhân có thể là:

1. **Refactoring không cập nhật comment:** logic di chuyển sang hàm/lớp khác; comment vẫn ở vị trí cũ và gắn với một thao tác không còn tồn tại.
2. **Thay đổi nghiệp vụ:** tỷ lệ, ngưỡng, thời điểm áp dụng hoặc chính sách lỗi đổi nhưng comment và ví dụ chưa được cập nhật.
3. **Thay đổi phụ thuộc:** thư viện, API, tính năng cache hoặc cơ chế retry thay đổi; bình luận về hành vi của dependency không còn đúng.
4. **Sao chép comment:** developer copy một khối code rồi sửa logic nhưng giữ comment của nơi gốc.
5. **Gộp nhiều trách nhiệm:** một hàm có Long Method hoặc Large Class chứa nhiều nhánh, comment "mô tả toàn hàm" không thể bao quát mọi điều kiện.
6. **Bình luận viết trước triển khai:** câu "sẽ luôn xác thực" được xem như bảo đảm, trong khi chưa có test hoặc nhánh xử lý đầy đủ.
7. **Hợp đồng nhiều phiên bản:** comment nói theo API v1 nhưng code đã thêm nhánh v2, hoặc ngược lại.

Comment drift càng dễ xuất hiện khi **một tri thức phải được cập nhật thủ công ở nhiều nơi**: quy tắc trong code, bình luận, tài liệu và test. Đó là lý do cần chủ sở hữu rõ, kiểm thử hợp đồng và quy trình review phù hợp, thay vì cố "xóa hết comment".

## 4. Ví dụ xuyên suốt: comment phí vận chuyển mâu thuẫn với code

Giả sử một ứng dụng bán hàng tính phí vận chuyển dựa trên **khu vực**, **hình thức giao** và **tổng giá trị hàng**. Số tiền biểu diễn bằng cent; đầu vào là số nguyên không âm, nằm trong miền số an toàn của JavaScript. Hai khu vực minh họa là `domestic` và `international`.

### 4.1. Trước: comment khẳng định một hợp đồng, code thực thi hợp đồng khác

~~~ts
// shipping.ts
export type ShippingZone = "domestic" | "international";

export function shippingFeeCents(
  subtotalCents: number,
  zone: ShippingZone,
  express: boolean
): number {
  // Mọi đơn từ 5.000 cent được miễn ship, kể cả giao nhanh.
  if (zone === "domestic" && !express && subtotalCents >= 7_500) {
    return 0;
  }

  if (zone === "domestic") {
    return express ? 1_800 : 500;
  }

  return express ? 4_500 : 2_500;
}
~~~

Comment đưa ra **hai khẳng định** không đúng với hành vi hiện tại:

- **Ngưỡng:** comment nói 5.000 cent; code dùng 7.500 cent.
- **Phạm vi:** comment nói "mọi đơn, kể cả giao nhanh"; code chỉ miễn phí khi `zone === "domestic"` và `!express`.

Thử một bảng tình huống:

| Tình huống | Kỳ vọng nếu tin comment | Hành vi thực tế của code |
| --- | --- | --- |
| Nội địa, tiêu chuẩn, 5.000 cent | Miễn phí | 500 cent |
| Nội địa, tiêu chuẩn, 7.500 cent | Miễn phí | 0 cent |
| Nội địa, giao nhanh, 10.000 cent | Miễn phí | 1.800 cent |
| Quốc tế, tiêu chuẩn, 10.000 cent | Miễn phí | 2.500 cent |
| Quốc tế, giao nhanh, 10.000 cent | Miễn phí | 4.500 cent |

Đây là **bằng chứng về sự mâu thuẫn**; chưa phải kết luận rằng code cần đổi về ngưỡng 5.000. Phải đối chiếu chính sách vận chuyển hiện hành, yêu cầu sản phẩm, tài liệu được phê duyệt hoặc bản ghi quyết định, rồi mới chọn hành động.

### 4.2. Ba giả thuyết cần phân biệt

**Giả thuyết A — Code đúng, comment cũ.** Chính sách đã đổi từ 5.000 lên 7.500 cent và chỉ áp dụng với giao tiêu chuẩn nội địa, nhưng comment bị bỏ quên. **Hướng sửa:** cập nhật/bỏ comment sai; cân nhắc đặt tên cho ngưỡng và điều kiện; giữ hành vi.

**Giả thuyết B — Comment phản ánh hợp đồng đúng, code có bug.** Chính sách vẫn miễn phí từ 5.000 cent cho mọi loại vận chuyển; code thêm điều kiện sai. **Hướng sửa:** tạo bug fix với test kỳ vọng mới, đánh giá tác động thanh toán và cập nhật code; đây là **thay đổi chức năng**, không đơn thuần là sửa comment.

**Giả thuyết C — Cả hai đều chưa đầy đủ.** Chính sách khác theo chương trình khuyến mại, vùng địa lý hoặc thời điểm; cả comment lẫn code đã bỏ sót một chiều biến đổi. **Hướng sửa:** làm rõ hợp đồng, xây bảng quyết định và test phù hợp trước khi tái cấu trúc.

Thứ tự chẩn đoán này ngăn việc "code trông khác comment, vậy xóa comment" hoặc "comment viết rõ thế này, vậy code phải sai" trở thành quyết định máy móc.

### 4.3. Khóa hành vi hiện tại bằng characterization tests

Nếu chưa xác định đặc tả chính thức, có thể viết **characterization tests** để ghi lại code đang làm gì. Test bên dưới dùng Vitest, giả sử hàm `shippingFeeCents` được export từ `shipping.ts`:

~~~ts
import { describe, expect, it } from "vitest";
import { shippingFeeCents } from "./shipping";

describe("hành vi phí vận chuyển đang tồn tại", () => {
  it("nội địa tiêu chuẩn dưới ngưỡng có phí 500 cent", () => {
    expect(shippingFeeCents(7_499, "domestic", false)).toBe(500);
  });

  it("nội địa tiêu chuẩn tại ngưỡng được miễn phí", () => {
    expect(shippingFeeCents(7_500, "domestic", false)).toBe(0);
  });

  it("nội địa giao nhanh vẫn có phí khi trên ngưỡng", () => {
    expect(shippingFeeCents(10_000, "domestic", true)).toBe(1_800);
  });

  it("quốc tế tiêu chuẩn có phí riêng", () => {
    expect(shippingFeeCents(10_000, "international", false))
      .toBe(2_500);
  });

  it("quốc tế giao nhanh có phí riêng", () => {
    expect(shippingFeeCents(10_000, "international", true))
      .toBe(4_500);
  });
});
~~~

Những test này chỉ chứng minh **hàm hiện đang trả kết quả đã quan sát**, không chứng minh đó là **chính sách đúng**. Khi sản phẩm xác nhận đặc tả, cần thêm hoặc điều chỉnh test kỳ vọng từ nguồn độc lập. Nếu đặc tả yêu cầu khác, một số test characterization có thể phải thay bằng test mới trong commit bug fix.

### 4.4. Sau khi xác nhận A: sửa comment và làm rõ ý nghĩa, giữ hành vi

Giả sử người sở hữu nghiệp vụ đã xác nhận: **chỉ đơn nội địa giao tiêu chuẩn với tổng hàng từ 7.500 cent mới được miễn phí; các mức phí còn lại giữ nguyên**. Khi đó có thể tổ chức lại code:

~~~ts
// shipping.ts
export type ShippingZone = "domestic" | "international";

const FREE_DOMESTIC_STANDARD_THRESHOLD_CENTS = 7_500;
const DOMESTIC_STANDARD_FEE_CENTS = 500;
const DOMESTIC_EXPRESS_FEE_CENTS = 1_800;
const INTERNATIONAL_STANDARD_FEE_CENTS = 2_500;
const INTERNATIONAL_EXPRESS_FEE_CENTS = 4_500;

export function shippingFeeCents(
  subtotalCents: number,
  zone: ShippingZone,
  express: boolean
): number {
  const isDomesticStandard = zone === "domestic" && !express;

  // Chương trình miễn phí chỉ áp dụng giao tiêu chuẩn nội địa;
  // giao nhanh và quốc tế được tính theo mức phí riêng.
  if (
    isDomesticStandard &&
    subtotalCents >= FREE_DOMESTIC_STANDARD_THRESHOLD_CENTS
  ) {
    return 0;
  }

  if (zone === "domestic") {
    return express
      ? DOMESTIC_EXPRESS_FEE_CENTS
      : DOMESTIC_STANDARD_FEE_CENTS;
  }

  return express
    ? INTERNATIONAL_EXPRESS_FEE_CENTS
    : INTERNATIONAL_STANDARD_FEE_CENTS;
}
~~~

Bản này giữ nguyên chữ ký và các kết quả của hàm trước; **hằng số có tên** thay cho magic number, biến `isDomesticStandard` làm rõ tổ hợp điều kiện. Comment mới tập trung vào **lý do giới hạn phạm vi**, còn chi tiết số tiền đã nằm ở tên hằng số và code.

Nếu tên hằng và điều kiện đã diễn đạt đủ, cũng có thể **không cần thêm comment mô tả lại từng dòng**. Với chính sách quan trọng, comment giải thích *vì sao giao nhanh bị loại khỏi ưu đãi* hoặc chỉ đến tài liệu quyết định đang được quản lý có thể hữu ích hơn.

**Điều cần kiểm tra sau refactoring:** test chức năng vẫn đạt; không đổi thứ tự nhánh có tác dụng phụ (ví dụ này không có I/O); các caller và giao diện API vẫn dùng cùng đơn vị cent; không phát sinh mức phí khác cho trường hợp biên.

## 5. Quy trình xác minh mâu thuẫn một cách có hệ thống

Khi gặp comment đáng nghi, hãy đi từ phát hiện đến quyết định theo quy trình dưới đây:

~~~mermaid
flowchart TD
    A["Thấy comment có vẻ không đúng"] --> B["Viết lại từng khẳng định có thể kiểm tra"]
    B --> C["Đọc code, caller, nhánh lỗi và tác dụng phụ"]
    C --> D["Tái hiện hành vi bằng test/dữ liệu đại diện"]
    D --> E["Đối chiếu yêu cầu, contract và lịch sử thay đổi"]
    E --> F{"Nguồn có thẩm quyền xác nhận gì?"}
    F -- "Code đang đúng" --> G["Cập nhật hoặc xóa comment cũ; làm rõ tên/ranh giới"]
    F -- "Comment mô tả yêu cầu đúng" --> H["Tạo bug fix, test đặc tả và đổi hành vi có chủ đích"]
    F -- "Chưa rõ" --> I["Ghi bất đồng, làm rõ với chủ sở hữu; không đoán"]
    G --> J["Review comment và test sau sửa"]
    H --> J
    I --> K["Giữ dấu vết nguồn chưa rõ, đánh giá rủi ro"]
~~~

### Bước 1 — Chuyển câu văn thành khẳng định kiểm chứng được

Thay vì ghi chung "comment sai", hãy ghi:

> "Comment nói `shippingFeeCents` miễn phí mọi đơn từ 5.000 cent, nhưng nhánh miễn phí chỉ chạy khi `zone` là nội địa, không giao nhanh và `subtotalCents >= 7_500`."

Một comment có thể chứa nhiều mệnh đề; hãy kiểm tra **từng mệnh đề**. Từ "mọi", "luôn", "không bao giờ", "chỉ", "không có tác dụng phụ" thường cho thấy một lời khẳng định mạnh cần được đối chiếu với nhánh ngoại lệ.

### Bước 2 — Lần theo đúng hành vi chạy

Đọc thân hàm chưa chắc đủ. Cần kiểm tra:

- **Caller** truyền dữ liệu gì, có bước chuẩn hóa/validate trước không?
- Có nhánh `return`, `throw`, `continue`, `catch`, guard clause bị comment bỏ qua không?
- Có gọi phương thức **I/O, cache, queue, database, logger** hoặc cập nhật trạng thái không?
- Có **feature flag**, cấu hình môi trường, quyền truy cập, mốc thời gian hoặc phiên bản API đổi hành vi không?
- Hàm đồng bộ hay bất đồng bộ; có await, retry, timeout hoặc xử lý lỗi khác với comment không?

Đặc biệt với phần bảo mật, comment "đầu vào đã được sanitize" không thay thế bằng chứng kiểm tra tại ranh giới tin cậy. Một khẳng định "thread-safe" cũng không thay thế đánh giá cơ chế đồng bộ và test cạnh tranh.

### Bước 3 — Đối chiếu nhiều nguồn bằng chứng

| Nguồn | Cung cấp điều gì? | Giới hạn |
| --- | --- | --- |
| **Code đang chạy** | Hành vi trong phiên bản và điều kiện cụ thể | Có thể đang sai yêu cầu |
| **Unit/characterization tests** | Hành vi đã được ghi nhận và bảo vệ | Có thể kiểm tra hành vi cũ sai hoặc bỏ sót ca biên |
| **Integration/contract tests** | Hành vi tại ranh giới API, dữ liệu, dịch vụ | Có thể chưa bao phủ mọi phiên bản consumer |
| **Yêu cầu nghiệp vụ/chính sách được xác nhận** | Hành vi *phải* đạt và các ngoại lệ | Có thể không cập nhật hoặc thiếu chi tiết nếu quản lý kém |
| **Lịch sử commit/PR, issue, ADR** | Vì sao nhánh, hằng số hoặc comment thay đổi | Cần đọc bối cảnh; commit message không phải đặc tả tuyệt đối |
| **Log/trace/telemetry có kiểm soát** | Dấu vết các đường chạy thực tế | Không quan sát được mọi đầu vào; không chứng minh hành vi mong muốn |

Khi bằng chứng mâu thuẫn, người sở hữu nghiệp vụ hoặc hợp đồng được thống nhất cần quyết định. **Đừng ưu tiên comment chỉ vì nó viết dưới dạng một câu chắc chắn.**

### Bước 4 — Viết bảng quyết định và test biên

Với comment về điều kiện, hãy lập bảng gồm các chiều nghiệp vụ: mức tiền, vùng, loại khách, trạng thái, loại giao hàng và thời điểm. Chọn ca **ngay dưới, tại và trên ngưỡng**, cộng với các trường hợp loại trừ. Bảng quyết định giúp phát hiện khi comment "mọi đơn" thực ra chỉ áp dụng cho một nhánh.

Với comment về tác dụng phụ, hãy dùng spy/mock để kiểm tra **hàm đã gọi gì và theo thứ tự nào**; sau đó bổ sung integration test khi cần, vì fake chưa chứng minh giao dịch hoặc hệ thống ngoài hoạt động đúng.

### Bước 5 — Phân loại thay đổi cần thực hiện

**Nếu comment sai, code đúng:** sửa hoặc xóa comment; cân nhắc đổi tên biến/hàm, trích hằng số hoặc Extract Function để ý định rõ ngay trong mã. Đây có thể là một refactoring nhỏ bảo toàn hành vi.

**Nếu code sai hợp đồng:** viết test độc lập từ yêu cầu đã xác nhận rồi sửa code; chú ý dữ liệu lịch sử và consumer cũ. Đây là **bug fix hoặc thay đổi nghiệp vụ**, cần được review theo rủi ro chức năng.

**Nếu cả hai sai hoặc thiếu:** làm rõ quy tắc trước; có thể tách trách nhiệm đang bị trộn, nhưng tránh gắn ngay một lời giải thích chưa kiểm chứng lên code.

## 6. Nhận biết các bình luận chỉ mô tả *cách làm* thay vì *lý do*

Comment kém thường chỉ thuật lại cú pháp mà người đọc đã thấy:

~~~ts
// Tăng chỉ số lên một.
index++;

// Nếu người dùng chưa hoạt động thì trả false.
if (!user.active) return false;
~~~

Hai bình luận trên không bổ sung nhiều thông tin và dễ trở thành nhiễu. Nếu chúng không phải một phần tài liệu hướng dẫn học lập trình, thường có thể bỏ mà không mất tri thức.

Ngược lại, một comment giải thích **lý do không hiển nhiên** có giá trị:

~~~ts
// Hóa đơn đã phát hành phải giữ tỷ giá khóa tại thời điểm mua;
// không tính lại theo tỷ giá hiện tại khi đọc lịch sử giao dịch.
const amount = invoice.lockedExchangeAmount;
~~~

Lý do này có thể không suy ra từ tên biến và giúp bảo vệ một bất biến nghiệp vụ. Nếu quyết định có nguồn tài liệu ổn định, comment có thể tham chiếu mã quyết định/ADR phù hợp. Không nên để một URL bên ngoài là **nơi duy nhất** chứa quy tắc, vì liên kết có thể hỏng hoặc thay đổi.

### 6.1. Comment thay cho tên gọi rõ ràng

~~~ts
// Nếu khách VIP và tổng tiền trên ngưỡng thì được hưởng giảm giá.
if (customer.tier === "vip" && subtotalCents >= 10_000) {
  // ...
}
~~~

Nếu điều kiện được dùng lặp lại, một **hàm hoặc biến có tên** có thể tự diễn đạt quy tắc:

~~~ts
const qualifiesForVipDiscount =
  customer.tier === "vip" && subtotalCents >= 10_000;

if (qualifiesForVipDiscount) {
  // ...
}
~~~

Chú thích thứ nhất có thể trở nên dư thừa sau khi tên đủ rõ. Nhưng nếu `10_000` là ngưỡng kinh doanh do chính sách quản lý, nên dùng hằng có tên phù hợp và test giới hạn. Mục tiêu là giảm việc phải **đồng bộ hai bản mô tả một điều**.

### 6.2. Comment che Long Method hoặc Large Class

Một hàm có các khối:

~~~text
// 1. Đọc dữ liệu
// 2. Validate dữ liệu
// 3. Tính giá
// 4. Ghi vào database
// 5. Gửi thông báo
~~~

Những comment này giúp người đọc chia pha, nhưng **không giải quyết** nếu hàm ôm nhiều lý do thay đổi và tác dụng phụ. Khi một khối có trách nhiệm rõ, có thể dùng `Extract Function`; khi một lớp vừa tính giá vừa gửi mail, có thể cần `Extract Class` hoặc phân lại ranh giới phụ thuộc. Cần kiểm chứng bằng test thay vì tách máy móc mỗi đoạn comment thành một phương thức.

## 7. Bình luận không nên xóa tùy tiện

Không phải mọi comment đều đáng nghi. Một số loại mang thông tin mà code đơn thuần khó thể hiện:

| Loại comment | Ví dụ giá trị | Cách duy trì |
| --- | --- | --- |
| **Rationale / quyết định kiến trúc** | Vì sao chọn outbox thay vì gửi trực tiếp sau khi commit | Giải thích điều kiện, ràng buộc và liên kết tới quyết định còn hiệu lực |
| **Giải thích tương thích** | API v1 phải giữ cách làm tròn cũ cho client chưa di chuyển | Gắn với phiên bản, contract test và kế hoạch deprecation |
| **Giải thích bảo mật** | Vì sao phải kiểm tra chữ ký trước khi deserialize payload | Đối chiếu đường chạy thực tế và kiểm thử âm tính |
| **Giới hạn của thuật toán** | Chỉ đúng với đầu vào đã sắp xếp hoặc số nguyên không âm | Biến tiền điều kiện thành validate/type/test nếu có thể |
| **Workaround phụ thuộc** | Tránh một lỗi đã biết của thư viện bản X | Ghi điều kiện gỡ bỏ, phiên bản chịu ảnh hưởng và test hồi quy |
| **Thông báo pháp lý/license** | Quyền sử dụng hoặc nguồn tác giả bắt buộc | Giữ theo nghĩa vụ pháp lý/giấy phép áp dụng |
| **Mã sinh tự động** | "Generated; edit the schema/template instead" | Xác định nguồn chân lý, không sửa output bị ghi đè |

Một comment tốt có thể giải thích **vì sao không chọn cách tưởng như đơn giản hơn**. Xóa nó chỉ vì code đã đọc được có thể khiến người sau lặp lại một lỗi cũ.

### 7.1. Không dùng comment như cơ chế bảo đảm

Câu `// Đã kiểm tra quyền ở nơi gọi` không bảo vệ một endpoint nếu caller mới bỏ qua bước kiểm tra. Chỉ khi ranh giới tin cậy và contract thực sự bảo đảm tiền điều kiện ấy, cùng với test/kiểm soát thích hợp, nhận xét mới có ý nghĩa. Với điều kiện quan trọng, nên thể hiện bằng **validation, API, type hoặc test**, không dựa vào comment để tạo cảm giác an toàn.

### 7.2. TODO/FIXME cần tính hành động được

Nhận xét như:

~~~ts
// TODO: sửa tạm cho sạch khi có thời gian.
~~~

khó hữu ích vì không nói rõ **việc gì**, **vì sao cần** và **khi nào thực hiện**. Nếu team dùng TODO để quản lý công việc, hãy mô tả rủi ro và liên hệ issue hoặc điều kiện cụ thể. Chẳng hạn:

~~~ts
// TODO (issue PRICING-142): bỏ nhánh policy v1 sau khi mọi
// consumer đã chuyển sang v2; giữ contract test v1 đến lúc đó.
~~~

Ví dụ issue id chỉ mang tính minh họa, không đại diện cho một issue thật. Một TODO được viết rõ vẫn có thể trở nên lỗi thời; cần xem điều kiện kết thúc và trạng thái issue khi chạm vào đoạn mã.

## 8. Kiểm tra bình luận tại ranh giới công khai

Bình luận nằm trong **API documentation, JSDoc, OpenAPI description, README hoặc ví dụ SDK** có thể ảnh hưởng người dùng bên ngoài nhiều hơn comment nội bộ.

Ví dụ:

~~~ts
/**
 * Tìm đơn hàng theo id.
 * @returns null nếu không tìm thấy.
 */
export async function findOrder(
  id: string
): Promise<Order | null> {
  const record = await db.findOrder(id);
  if (record === undefined) return null;
  return record;
}
~~~

Trong phiên bản trên, mô tả phù hợp với việc trả `null` khi `db.findOrder` trả `undefined`. Nhưng nếu triển khai đổi thành `throw new NotFoundError()` thì phải kiểm tra **cả runtime behavior, public type, tài liệu và contract tests**.

Với thay đổi API công khai, câu hỏi không chỉ là comment nào sai. Còn cần đánh giá:

- Consumer đã phụ thuộc vào kết quả hoặc lỗi cũ chưa?
- Phiên bản API và chính sách tương thích cho phép thay đổi này không?
- Có dữ liệu và bản ghi lịch sử cần giữ semantics cũ không?
- Tài liệu được sinh từ source nào, có cần sửa schema/template rồi tái sinh không?
- Ví dụ sử dụng và test của SDK có còn đúng sau thay đổi không?

Nếu chỉ sửa tài liệu mà code vẫn vi phạm hợp đồng, rủi ro còn nguyên. Nếu chỉ sửa code và bỏ qua tài liệu công khai, consumer có thể tiếp tục tích hợp sai.

## 9. Kỹ thuật hỗ trợ phát hiện bình luận lỗi thời

Không có công cụ nào tự hiểu mọi ý nghĩa nghiệp vụ, nhưng có thể hỗ trợ **khoanh vùng**:

1. **Tìm từ khóa khẳng định mạnh:** `always`, `never`, `only`, "luôn", "mọi", "không bao giờ", "chắc chắn", cùng những cụm như "không thay đổi dữ liệu", "O(1)", "thread-safe".
2. **Tìm comment liên quan chính sách hoặc số:** ngưỡng tiền, mức thuế, thời gian cache, mặc định, trạng thái, số lần retry.
3. **Đối chiếu diff code/comment:** nếu điều kiện hoặc hằng số đổi mà comment gần đó không đổi, đánh dấu cho review; tuy nhiên thay code mà giữ comment **không chứng minh** comment sai.
4. **Kiểm tra JSDoc và chữ ký:** `@param`, `@returns`, `@throws`, tiền điều kiện, đơn vị đo và phần kiểu trả về.
5. **Đọc lịch sử tác giả và lý do quyết định:** commit/PR nào đổi logic; có test mới tương ứng không?
6. **Tìm đoạn sao chép:** comment giống nhau đi cùng các phiên bản code đã phát triển khác nhau.
7. **Dùng test biên và kiểm thử tích hợp:** tái hiện nhánh mà comment nói là "luôn" hoặc "không bao giờ".

Nếu dùng lệnh tìm kiếm, có thể bắt đầu từ **phạm vi file đang được sửa** thay vì quét cả repo rồi kết luận từ số lượng:

~~~bash
rg -n "TODO|FIXME|always|never|luôn|không bao giờ" src
~~~

Đây là ví dụ cú pháp cho môi trường có `rg` và thư mục `src`; nó chỉ tìm **ứng viên**. Lệnh không xác nhận được sự thật của câu bình luận, và dự án có thể dùng tên thư mục/ngôn ngữ khác.

### 9.1. Một phép kiểm tra tự động nên báo "cần xem", không tự sửa

Ví dụ một rule nội bộ có thể phát hiện khi literal `5_000` được nhắc trong comment gần điều kiện mới dùng `7_500`. Nhưng có thể comment nhắc **ngưỡng cũ để giải thích migration**, khi đó tự thay số sẽ làm hỏng lịch sử.

Tương tự, một công cụ mô hình ngôn ngữ có thể nêu nghi vấn "comment nói luôn trả true, nhưng có nhánh return false", song vẫn phải kiểm tra **caller, môi trường và hợp đồng**. Hãy xem kết quả phân tích là hướng điều tra, không phải nguồn sự thật duy nhất.

## 10. Ưu tiên sửa comment theo rủi ro

Không phải mọi comment sai lệch đều có cùng mức độ nghiêm trọng:

| Trường hợp | Ưu tiên tương đối | Lý do |
| --- | --- | --- |
| Comment mô tả sai cách kiểm tra quyền truy cập | **Cao** | Có thể dẫn đến giả định bảo mật không đúng |
| Comment sai về số tiền/thuế/hoàn tiền | **Cao** | Rủi ro tài chính, dữ liệu và sai hợp đồng |
| JSDoc công khai sai về lỗi hoặc giá trị trả về | **Cao đến vừa** | Consumer tích hợp sai hoặc khó xử lý lỗi |
| Comment sai về retry/idempotency/transaction | **Cao** | Có thể gây xử lý lặp, mất dữ liệu hoặc trạng thái từng phần |
| Comment thuật lại sai một phép gán cục bộ | **Thường thấp hơn** | Ít ảnh hưởng ngoài phạm vi đọc một đoạn mã |
| TODO cũ không rõ trạng thái | **Tùy tác động** | Cần xem rủi ro bị che và tần suất đụng vào mã |

Các mức là **minh họa**; ưu tiên thực tế còn phụ thuộc hệ thống đang chạy, hậu quả khi hiểu sai, mức tiếp xúc với thay đổi và khả năng kiểm chứng. Comment sai ở luồng hiếm sử dụng nhưng liên quan xóa dữ liệu vẫn có thể quan trọng.

## 11. Đánh giá mối quan hệ với các code smell khác

| Code smell | Comment có thể đang che điều gì? | Cách kiểm chứng |
| --- | --- | --- |
| **Long Method** | Comment chia hàm thành nhiều bước, nhưng nhánh và trách nhiệm bị trộn | Đọc luồng end-to-end, xem có khối có mục đích riêng để Extract Function không |
| **Large Class** | Comment "phần thanh toán", "phần gửi mail" trong cùng class, dù có lý do thay đổi độc lập | Lập nhóm phương thức theo dữ liệu, bất biến và lịch sử sửa đổi |
| **Duplicate Code** | Nhiều comment cùng mô tả một chính sách nhưng code ở mỗi nơi đã lệch | So sánh semantics và bản cập nhật chính sách ở các caller |
| **Feature Envy** | Comment giải thích hàng loạt trường của đối tượng khác mà hàm cần đọc để tự quyết định | Xem ai sở hữu dữ liệu và hành vi, cân nhắc Move Method/adapter |
| **Shotgun Surgery** | Comment ở nhiều file phải đổi cùng một quy tắc, trong khi code cũng phân tán | Đọc PR co-change, tìm nguồn chân lý và giảm các nơi phải đồng bộ |
| **Comments masking problems** | Comment lặp code, lỗi thời hoặc tự nhận điều chưa được bảo đảm | Đối chiếu hành vi thực, test, contract và lý do quyết định |

Một refactoring tốt có thể **giảm nhu cầu bình luận mô tả code** bằng cách đặt tên rõ, trích hằng số và tách trách nhiệm. Nhưng vẫn giữ những bình luận giải thích **lý do và ngoại lệ** mà cấu trúc mã không diễn đạt đầy đủ.

## 12. Tình huống luyện chẩn đoán

### Tình huống A — "Không có I/O" nhưng gọi API ngoài

Một hàm `calculateRiskScore` có comment "hàm thuần, không phụ thuộc mạng", nhưng triển khai mới gọi dịch vụ chống gian lận qua HTTP để lấy một hệ số.

**Câu hỏi:** có nên chỉ xóa comment?

**Gợi ý:** cần kiểm tra hợp đồng, latency và caller trước. Nếu caller giả định hàm thuần hoặc đồng bộ, việc gọi mạng là thay đổi đáng kể về trách nhiệm và lỗi. Có thể cần tách bước lấy dữ liệu ngoài khỏi phép tính thuần, đổi tên và test, hoặc sửa lại hợp đồng có chủ đích. Không vội coi đây chỉ là lỗi chú thích.

### Tình huống B — Chú thích về TTL khác cấu hình hiện tại

Comment ghi "cache tồn tại 15 phút", code cấu hình `ttlSeconds = 60`. Một người định đổi ngay TTL thành 900 giây cho "đúng comment".

**Gợi ý:** kiểm tra lý do thay TTL trong PR, chính sách cache hiện hành, yêu cầu freshness và số liệu vận hành. Đổi 60 thành 900 là **thay đổi hành vi**, có thể làm dữ liệu stale. Nếu 60 giây là đúng, cập nhật comment hoặc bỏ comment lặp số và đặt tên biến rõ.

### Tình huống C — Comment mô tả "mọi khách" nhưng code loại trừ nhóm

Hàm chiết khấu có comment "mọi khách VIP nhận 20%", nhưng code loại trừ đơn hoàn tiền và yêu cầu subtotal trên ngưỡng. Reviewer cần xác định liệu comment quá tổng quát hay điều kiện bị thêm sai.

**Gợi ý:** lập bảng các chiều `tier`, `orderType`, `subtotal`; test các ngưỡng; đối chiếu chính sách hiện hành. Sau khi xác nhận, đặt tên điều kiện đủ giảm giá và ghi lại rationale cho những ngoại lệ khó suy ra.

### Tình huống D — TODO tồn tại sau khi chức năng đã hoàn tất

Code còn `// TODO: thêm kiểm tra chữ ký webhook` trong khi logic đã kiểm tra chữ ký ở middleware riêng. Một developer xóa TODO vì thấy thừa.

**Gợi ý:** trước hết xác minh mọi đường vào webhook đều đi qua middleware, test cả đường lỗi và đường bypass, và xác định trách nhiệm kiểm tra. Nếu đúng là đã bảo vệ đầy đủ, TODO lỗi thời có thể xóa; nếu có endpoint chưa qua middleware, đây là rủi ro cần sửa chứ không chỉ là comment cũ.

### Tình huống E — JSDoc và consumer đang không thống nhất

Thư viện công khai ghi `@returns null` khi thiếu dữ liệu, code hiện `throw`. Một số consumer xử lý null, số khác catch lỗi.

**Gợi ý:** xác định phiên bản và contract đang được hỗ trợ; kiểm tra mức dùng thực tế và test tích hợp; nếu hành vi phải đổi, cần migration rõ. Không âm thầm sửa comment để hợp với code và coi như đã giải quyết toàn bộ vấn đề.

## 13. Checklist khi review comment đáng nghi

- [ ] Đã trích thành **khẳng định cụ thể có thể kiểm tra** thay vì nhận xét "comment sai".
- [ ] Đã đọc cả **các nhánh, caller, ngoại lệ, tác dụng phụ và cấu hình** có ảnh hưởng tới hành vi.
- [ ] Đã so sánh comment với **test hiện có** và ca biên có thể tái hiện.
- [ ] Đã xác định **nguồn yêu cầu/hợp đồng có thẩm quyền**, không mặc định code hay comment luôn đúng.
- [ ] Đã kiểm tra **lịch sử PR/commit/issue** nếu thay đổi thiếu bối cảnh.
- [ ] Đã phân biệt việc **sửa comment/refactor giữ hành vi** với **bug fix đổi hành vi**.
- [ ] Đã xem comment có phải là giải thích **rationale, bảo mật, tương thích, hiệu năng hoặc nghĩa vụ pháp lý** cần giữ không.
- [ ] Đã giảm comment mô tả cú pháp khi tên biến, hằng số hoặc hàm có thể tự giải thích.
- [ ] Đã cập nhật test, tài liệu API và ví dụ sử dụng theo hợp đồng được xác nhận.
- [ ] Đã đánh giá những nơi cùng duy trì quy tắc để tránh comment và code tiếp tục lệch nhau.

### Ghi nhớ

**Một bình luận lỗi thời là tín hiệu cần kiểm chứng, không phải bằng chứng tự động rằng code sai hoặc bình luận nên bị xóa.** Để phát hiện và xử lý mâu thuẫn, hãy tách các khẳng định trong comment, lần theo hành vi thực, chạy test phù hợp, đối chiếu hợp đồng và lịch sử rồi quyết định đúng loại thay đổi. Giữ các bình luận giải thích lý do quan trọng; để tên, cấu trúc, test và hợp đồng giúp người đọc kiểm chứng những điều mã nguồn thực sự làm.
