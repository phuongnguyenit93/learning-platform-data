# Phân biệt tái cấu trúc, sửa lỗi, tối ưu và thay đổi yêu cầu

Trong quá trình cải thiện phần mềm, bốn hoạt động **tái cấu trúc mã (refactoring)**, **sửa lỗi (bug fixing)**, **tối ưu (optimization)** và **thay đổi yêu cầu (requirement change)** có thể làm cùng một đoạn mã trông khác đi. Tuy nhiên, mỗi hoạt động có **đích thay đổi** và **tiêu chí thành công** khác nhau. Phân biệt chúng giúp người phát triển chọn đúng test, giới hạn phạm vi chỉnh sửa, giải thích thay đổi với người review và triển khai an toàn.

Trong mô-đun **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, việc nhận diện các code smell như *Long Method*, *Large Class*, *Duplicate Code*, *Feature Envy* và *Shotgun Surgery* là bước phát hiện rủi ro về trách nhiệm và khả năng bảo trì. Code smell thường là **tín hiệu cần điều tra**, không mặc nhiên chứng minh chương trình đang sai. Vì vậy, trước khi quyết định refactor, cần xem ngữ cảnh, hành vi hiện tại, yêu cầu, test và các chỉ số có liên quan.

## 1. Bốn loại thay đổi giải quyết bốn câu hỏi

| Hoạt động | Câu hỏi chính | Điều dự kiến thay đổi | Tiêu chí xác nhận |
| --- | --- | --- | --- |
| **Refactoring** | Làm thế nào để mã dễ hiểu, dễ sửa và ít phụ thuộc hơn? | Cấu trúc nội bộ: tên, cách chia hàm/lớp, phân phối trách nhiệm, phụ thuộc... | Hành vi quan sát được trong phạm vi cam kết vẫn tương đương; mã dễ bảo trì hơn. |
| **Bug fixing** | Vì sao phần mềm đang làm sai điều đã được yêu cầu? | Hành vi sai ở một hoặc nhiều trường hợp | Test thể hiện yêu cầu đã có chuyển từ thất bại sang thành công; hành vi đúng khác không bị phá vỡ. |
| **Optimization** | Có thể dùng ít thời gian hoặc tài nguyên hơn để đạt cùng kết quả? | Thuật toán, cấu trúc dữ liệu, truy vấn, bộ nhớ, cache, cách chạy... | Kết quả nghiệp vụ tương đương theo hợp đồng; chỉ số hiệu năng hoặc tài nguyên cải thiện ở tải đại diện. |
| **Requirement change** | Sản phẩm phải đáp ứng quy tắc hoặc nhu cầu mới nào? | Hợp đồng chức năng/nghiệp vụ mong đợi | Tiêu chí chấp nhận mới được đáp ứng; ảnh hưởng tới người dùng, API và dữ liệu đã được xử lý. |

Các loại trên **có thể giao nhau**. Ví dụ, thay một phép tìm kiếm tuyến tính bằng bảng tra cứu vừa đổi cấu trúc mã vừa cải thiện tốc độ. Nên phân loại theo **mục tiêu, hợp đồng và bằng chứng chấp nhận**, thay vì chỉ nhìn vào cú pháp diff.

### Hiểu đúng “không đổi hành vi” trong refactoring

Refactoring giữ nguyên **hành vi quan sát được** trong phạm vi hợp đồng đã xác định. Hành vi có thể gồm:

- Giá trị trả về, kiểu dữ liệu, thứ tự kết quả và quy tắc làm tròn.
- Lỗi/ngoại lệ được ném ra, mã trạng thái HTTP và trường hợp biên.
- Tác động phụ: ghi cơ sở dữ liệu, phát sự kiện, gửi email, thay đổi trạng thái.
- Tính tương thích với caller, thứ tự thao tác khi có cam kết, định dạng dữ liệu công khai.

Không phải mọi chi tiết nội bộ đều là một phần hợp đồng. Chẳng hạn, đổi tên biến cục bộ không tác động tới người dùng. Ngược lại, đổi định dạng lỗi của API có thể phá vỡ ứng dụng khách dù phép tính chính vẫn cho cùng kết quả. Thời gian thực thi thường không phải giá trị chức năng, nhưng nếu có cam kết thời hạn (deadline), SLA/SLO hoặc tính đúng đắn dựa vào thời gian, thay đổi thời gian cũng phải được kiểm chứng.

**Điểm quan trọng:** test hiện có chỉ chứng minh những trường hợp mà chúng bao phủ. “Toàn bộ test đều xanh” là bằng chứng hữu ích, nhưng chưa đủ để kết luận mọi hành vi đều được bảo toàn.

## 2. Tình huống xuyên suốt: tính phí giao hàng

Giả sử hệ thống thương mại điện tử có **quy tắc đã được phê duyệt từ trước**:

- Giao nhanh luôn có phí 50.000đ.
- Giao tiêu chuẩn có phí 30.000đ; đơn hàng có giá trị **từ 500.000đ trở lên** được miễn phí.
- Số tiền đầu vào là số nguyên đồng Việt Nam, đã được kiểm tra hợp lệ ở lớp gọi.

Mã TypeScript đang chạy:

```ts
type DeliveryMode = "standard" | "express";

function shippingFee(totalVnd: number, mode: DeliveryMode): number {
  if (mode === "express") return 50_000;
  if (totalVnd > 500_000) return 0;
  return 30_000;
}
```

Điều kiện `totalVnd > 500_000` có lỗi biên: đơn **đúng 500.000đ** bị tính phí, trái quy tắc **từ 500.000đ trở lên**. Đây là một ví dụ hữu ích vì cùng một đoạn mã có thể là đối tượng của nhiều kiểu thay đổi khác nhau.

### 2.1. Refactoring: làm rõ mã nhưng giữ nguyên cách chạy hiện tại

Giả sử mục tiêu trước mắt chỉ là loại bỏ các *magic numbers* và làm rõ ý nghĩa của điều kiện. Một bước refactoring có thể là:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 500_000;
const STANDARD_FEE_VND = 30_000;
const EXPRESS_FEE_VND = 50_000;

function shippingFee(totalVnd: number, mode: DeliveryMode): number {
  if (mode === "express") return EXPRESS_FEE_VND;

  const qualifiesForFreeShipping =
    totalVnd > FREE_SHIPPING_THRESHOLD_VND;

  return qualifiesForFreeShipping ? 0 : STANDARD_FEE_VND;
}
```

Hàm dễ đọc hơn; các con số nghiệp vụ có tên. **Phép so sánh vẫn là `>`**, vì đây là bước chỉ thay đổi cấu trúc nội bộ. Với đầu vào `(500_000, "standard")`, cả phiên bản cũ lẫn bản vừa refactor đều trả **30.000đ**.

Việc giữ nguyên một lỗi đã biết nghe có vẻ ngược đời, nhưng nó làm rõ **hai thay đổi độc lập**: cải thiện cấu trúc và sửa quy tắc tính phí. Trong thực tế có thể sửa cả hai trong một chuỗi công việc, song nên tách bước/commit và test phù hợp để dễ xác minh, nhất là với luồng nghiệp vụ quan trọng. Nếu lỗi đang gây thiệt hại nghiêm trọng, ưu tiên sửa lỗi trước thay vì trì hoãn vì muốn refactor.

Test đặc trưng cho riêng bước refactoring là kiểm tra tính tương đương của hành vi hiện có, kể cả trường hợp biên:

```ts
// Kiểm thử đặc tả hành vi hiện tại, không khẳng định hành vi đó đúng nghiệp vụ.
expect(shippingFee(499_999, "standard")).toBe(30_000);
expect(shippingFee(500_000, "standard")).toBe(30_000);
expect(shippingFee(500_001, "standard")).toBe(0);
expect(shippingFee(500_000, "express")).toBe(50_000);
```

Đây là **characterization test**: ghi nhận chương trình *đang làm gì*, làm mốc bảo vệ trong khi tái cấu trúc. Nó khác với test xác nhận *chương trình phải làm gì* theo đặc tả nghiệp vụ. Không nên coi một kỳ vọng trong characterization test là quy tắc đúng mãi mãi.

### 2.2. Bug fixing: sửa kết quả sai so với yêu cầu đã có

Vì quy định hiện hành từ trước là miễn phí với đơn **từ 500.000đ**, cần sửa điều kiện:

```diff
- totalVnd > FREE_SHIPPING_THRESHOLD_VND
+ totalVnd >= FREE_SHIPPING_THRESHOLD_VND
```

Test nghiệp vụ phải chỉ rõ trường hợp lỗi:

```ts
expect(shippingFee(499_999, "standard")).toBe(30_000);
expect(shippingFee(500_000, "standard")).toBe(0); // Giá trị đúng theo quy định cũ
expect(shippingFee(500_001, "standard")).toBe(0);
expect(shippingFee(500_000, "express")).toBe(50_000);
```

Lúc này, thay đổi từ 30.000đ sang 0đ ở mốc 500.000đ là **cố ý**. Vì vậy, gọi riêng bước này là refactoring sẽ không chính xác. Test ghi nhận hành vi lỗi ở bước 2.1 cần được **thay thế hoặc cập nhật** bằng test theo đặc tả đúng; không duy trì đồng thời hai kỳ vọng mâu thuẫn.

Nếu không có tài liệu hoặc người sở hữu nghiệp vụ xác nhận mốc 500.000đ, đừng vội kết luận đây là bug. Có thể mã đúng với chính sách cũ, còn mong muốn miễn phí từ 500.000đ là **yêu cầu mới**. Ranh giới giữa bug và thay đổi yêu cầu được quyết định bởi **hợp đồng có hiệu lực tại thời điểm liên quan**, không chỉ bởi ý kiến của người viết mã.

### 2.3. Requirement change: chính sách đổi theo quyết định mới

Giả sử sau khi bug được sửa, bộ phận kinh doanh thông qua chính sách **từ ngày áp dụng mới, giao tiêu chuẩn chỉ miễn phí cho đơn từ 600.000đ**. Khi ấy, đổi:

```ts
const FREE_SHIPPING_THRESHOLD_VND = 600_000;
```

Việc sửa hằng số này tuy nhỏ về số dòng nhưng là **thay đổi yêu cầu**: đơn tiêu chuẩn 550.000đ trước đây được miễn phí, nay phải trả 30.000đ. Cần xác nhận ngày áp dụng, cách xử lý đơn đã tạo, quy định giá đã hiển thị cho người dùng và hệ thống liên quan (checkout, hóa đơn, thông báo). Kích thước diff không phản ánh độ lớn của thay đổi nghiệp vụ.

So sánh các phiên bản:

| Đầu vào | Mã ban đầu | Sau refactoring | Sau sửa bug theo chính sách 500.000đ | Sau yêu cầu mới 600.000đ |
| --- | ---: | ---: | ---: | ---: |
| Tiêu chuẩn, 499.999đ | 30.000đ | 30.000đ | 30.000đ | 30.000đ |
| Tiêu chuẩn, 500.000đ | 30.000đ | 30.000đ | **0đ** | 30.000đ |
| Tiêu chuẩn, 550.000đ | 0đ | 0đ | 0đ | **30.000đ** |
| Tiêu chuẩn, 600.000đ | 0đ | 0đ | 0đ | 0đ |
| Giao nhanh, 500.000đ | 50.000đ | 50.000đ | 50.000đ | 50.000đ |

Bảng thể hiện rõ: **refactoring** giữ nguyên các kết quả đang quan sát; **bug fixing** thay kết quả sai so với quy tắc cũ; **requirement change** thay chính quy tắc được chấp nhận. Các giá trị trong bảng chỉ áp dụng cho dữ kiện giả định của ví dụ.

## 3. Optimization: giữ kết quả, đo mức tiêu hao

Tối ưu thường nhằm giảm thời gian đáp ứng, CPU, số truy vấn, băng thông hoặc dung lượng bộ nhớ. Ví dụ, khi kết hợp nhiều đơn hàng với khách hàng, cách viết sau có thể phải quét mảng khách hàng nhiều lần:

```ts
interface Customer {
  id: string;
  name: string;
}

interface Order {
  id: string;
  customerId: string;
}

const rows = orders.map((order: Order) => ({
  orderId: order.id,
  customer: customers.find((c: Customer) => c.id === order.customerId),
}));
```

Với `n` đơn hàng và `m` khách hàng, phương pháp tìm tuyến tính có chi phí thời gian tệ nhất xấp xỉ **O(n × m)**. Nếu dữ liệu khách hàng không đổi trong quá trình xử lý, có thể tạo chỉ mục:

```ts
const customerById = new Map<string, Customer>();

for (const customer of customers) {
  // Giữ phần tử đầu tiên, tương đương Array.find nếu id trùng nhau.
  if (!customerById.has(customer.id)) {
    customerById.set(customer.id, customer);
  }
}

const rows = orders.map((order: Order) => ({
  orderId: order.id,
  customer: customerById.get(order.customerId),
}));
```

Tra cứu bằng `Map` có thời gian trung bình gần O(1); toàn bộ xử lý trung bình gần **O(n + m)**, đổi lại cần **O(m)** bộ nhớ phụ. Tính cải thiện thực tế phụ thuộc kích cỡ dữ liệu và môi trường chạy; với dữ liệu ít, chi phí khởi tạo chỉ mục có thể lớn hơn lợi ích.

Đây là **optimization** khi động cơ là loại bỏ điểm nghẽn đo được. Cần kiểm tra:

- Các bản ghi có `customerId` không tồn tại vẫn nhận `undefined` như trước.
- Nếu `id` trùng nhau, `Array.find` chọn phần tử **đầu tiên**; vì vậy không được tạo `Map` theo kiểu ghi đè phần tử cuối nếu muốn giữ nguyên hành vi.
- Danh sách khách hàng có ổn định trong suốt lần xử lý không? Chỉ mục tạo một lần có thể cho kết quả khác nếu dữ liệu bị thay đổi giữa các lần tra cứu.
- Benchmark với tập dữ liệu, kích cỡ, phân bố khóa và tải gần thực tế; đo latency (ví dụ p50/p95), CPU, bộ nhớ, kiểm soát việc chạy khởi động và lặp lại phép đo.

Một số tối ưu như cache, xử lý song song hoặc gom truy vấn còn có thể làm thay đổi độ mới dữ liệu, thứ tự xử lý, cách báo lỗi hoặc tính nhất quán. Nếu có thay đổi đó, phải ghi nhận như một điều chỉnh hợp đồng/rủi ro riêng và xác minh, không mặc định rằng “chạy nhanh hơn” đồng nghĩa “cùng hành vi”.

## 4. Liên hệ Code Smell: dấu hiệu không quyết định mục đích thay đổi

Một code smell là lời mời **đặt câu hỏi về thiết kế**, không phải nhãn tự động cho một lỗi hay yêu cầu phải viết lại. Ví dụ:

| Smell quan sát được | Rủi ro cần điều tra | Hướng refactoring có thể phù hợp | Khi nào vấn đề thuộc loại khác? |
| --- | --- | --- | --- |
| **Long Method** | Hàm ôm nhiều bước, khó đọc và kiểm thử nhánh | *Extract Function*, chia theo các bước có ý nghĩa nghiệp vụ | Nếu điều kiện trong hàm trả sai kết quả theo đặc tả, cần **bug fix**. |
| **Large Class** | Nhiều trách nhiệm, thay đổi tính năng này làm ảnh hưởng tính năng khác | *Extract Class*, *Move Method*, đặt ranh giới trách nhiệm | Nếu bổ sung quy trình xử lý mới, đó là **requirement change** dù có phải mở rộng lớp. |
| **Duplicate Code** | Cùng logic bị sao chép, nguy cơ sửa lệch giữa nhiều nơi | Trích xuất logic chung nếu các nhánh thực sự có cùng quy tắc | Nếu hai nơi vốn có chính sách khác nhau, hợp nhất máy móc có thể tạo **bug**. |
| **Feature Envy** | Phương thức đọc dữ liệu của đối tượng khác quá nhiều, trách nhiệm có thể đặt sai chỗ | *Move Method* sau khi xem bất biến và quyền sở hữu dữ liệu | Nếu chuyển logic qua service làm tăng số lượt gọi từ xa, có thể phát sinh vấn đề **hiệu năng**. |
| **Shotgun Surgery** | Một thay đổi nhỏ phải sửa nhiều tệp/lớp | Tập trung quy tắc, dùng điểm cấu hình hay abstraction phù hợp | Thay chính sách giao hàng ở nhiều hệ thống vẫn là **requirement change**, dù refactor giúp giảm phạm vi sửa sau này. |

Đừng áp dụng kỹ thuật chỉ vì nhìn thấy tên smell. Chẳng hạn, hai đoạn mã giống nhau về cú pháp nhưng khác ý nghĩa nghiệp vụ chưa chắc nên dùng chung; một *Large Class* có thể là ranh giới hợp lý nếu nó thực sự chịu một trách nhiệm thống nhất.

### Cách xác minh smell có đáng ưu tiên

Kết hợp nhiều dạng bằng chứng:

1. **Ngữ cảnh thay đổi:** lịch sử sửa lỗi, những chỗ thường phải chỉnh cùng lúc, số người hoặc nhóm chịu trách nhiệm.
2. **Mức độ hiểu và cô lập:** có thể giải thích trách nhiệm của hàm/lớp trong một câu không, test riêng một quy tắc có khó không?
3. **Độ an toàn:** có test cho luồng chính, biên, side effect và tích hợp quan trọng không?
4. **Chỉ số hỗ trợ:** độ phức tạp nhánh, độ dài phương thức, mức kết dính/phụ thuộc, số tệp phải sửa cho cùng một thay đổi; tránh dùng một ngưỡng máy móc làm phán quyết.
5. **Lợi ích dự kiến:** liệu refactor giúp các thay đổi sắp tới ít rủi ro và ít công sức hơn so với chi phí sửa hiện tại không?

Chẳng hạn, một phương thức dài 90 dòng nhưng ít nhánh và xử lý một pipeline rõ ràng có thể ít gây hại hơn phương thức 35 dòng chứa nhiều điều kiện nghiệp vụ chồng chéo. Chỉ số là dấu hiệu để điều tra; quyết định cuối cần dựa trên cách hệ thống vận hành và thay đổi.

## 5. Phân loại đúng trước khi sửa: quy trình ra quyết định

Khi nhận một yêu cầu kiểu “đoạn này khó bảo trì, tiện thể sửa luôn”, có thể đi theo các bước:

**Bước 1 — Ghi rõ vấn đề bằng một tình huống cụ thể.** Ví dụ: “Ở đơn tiêu chuẩn 500.000đ, hệ thống thu 30.000đ trong khi chính sách hiệu lực ghi miễn phí.” Phát biểu này kiểm chứng được hơn “hàm tính ship sai”.

**Bước 2 — Xác định hợp đồng và thời điểm hiệu lực.** Đọc acceptance criteria, tài liệu nghiệp vụ, hợp đồng API, các cam kết hiệu năng; đối chiếu với hành vi sản xuất và hỏi người sở hữu nghiệp vụ khi có mâu thuẫn. Hành vi hiện tại và hành vi đúng theo hợp đồng là **hai thông tin khác nhau**.

**Bước 3 — Chọn mục tiêu chính của từng thay đổi.**

- Mong muốn sửa cấu trúc mà vẫn giữ cách hệ thống hành xử: **refactoring**.
- Hành vi hiện tại vi phạm quy tắc vốn đã có hiệu lực: **bug fixing**.
- Kết quả đáp ứng hợp đồng nhưng chi phí tài nguyên vượt mục tiêu: **optimization**.
- Quy tắc mong đợi hoặc khả năng sản phẩm vừa được quyết định thay đổi: **requirement change**.

**Bước 4 — Chọn bộ bằng chứng phù hợp.**

| Loại thay đổi | Test/bằng chứng nên có trước và sau | Rủi ro cần chú ý |
| --- | --- | --- |
| Refactoring | Characterization test, unit/integration test, đối chiếu output và side effect, kiểm thử hồi quy | Thay đổi hành vi vô tình do tách hàm, đổi thứ tự hoặc chuyển trách nhiệm |
| Bug fixing | Test tái hiện lỗi theo đặc tả **đỏ trước**, xanh sau; test trường hợp lân cận | Sửa quá rộng, sửa triệu chứng mà không xử lý nguyên nhân |
| Optimization | Baseline hiệu năng, test tương đương kết quả, benchmark có khả năng lặp lại, theo dõi bộ nhớ/tài nguyên | Cải thiện tình huống giả lập nhưng làm tệ tải thực; khác biệt do cache, đồng thời, thứ tự |
| Requirement change | Acceptance criteria mới, test nghiệp vụ mới, test tương thích và kế hoạch chuyển đổi | Người dùng hoặc hệ thống tích hợp phụ thuộc vào chính sách cũ |

**Bước 5 — Giới hạn thay đổi thành các phần dễ review.** Ví dụ cho tình huống giao hàng: thêm test tái hiện lỗi; sửa `>` thành `>=`; sau đó mới đặt tên hằng số hoặc trích xuất phương thức nếu cần. Nếu đã refactor trước, tách commit có test bảo toàn hành vi rồi commit sửa bug. Thứ tự lựa chọn theo mức độ cấp bách và rủi ro thực tế.

**Bước 6 — Kiểm tra đúng loại kết quả.** Với refactoring, kiểm tra tính tương đương và tác động lên chất lượng thiết kế; với bug fix, kiểm tra quy tắc cũ được thực hiện đúng; với optimization, so chỉ số với baseline; với yêu cầu mới, kiểm tra tiêu chí chấp nhận và khả năng triển khai theo giai đoạn.

**Bước 7 — Ghi rõ trong mô tả thay đổi.** Một PR dễ review nên nêu vấn đề, hành vi trước/sau, phạm vi bị ảnh hưởng, test và số đo (nếu có). Khi PR bao gồm nhiều hoạt động, ghi riêng từng mục tiêu để người review không nhầm một khác biệt nghiệp vụ là “chỉ refactor”.

### Cách đọc một diff khi nghi có nhiều mục tiêu

Hãy hỏi lần lượt:

1. **Đầu ra hoặc side effect thay đổi ở tình huống nào?** Nếu có, mô tả trường hợp đó.
2. **Hợp đồng cũ đã quy định kết quả mới chưa?** Nếu có và trước đây làm sai, đó là sửa lỗi. Nếu hợp đồng cũng đổi, đó là thay đổi yêu cầu.
3. **Nếu không có thay đổi chức năng, mục tiêu có phải cải thiện hiệu năng được đo không?** Nếu có, đánh giá như tối ưu.
4. **Cấu trúc bên trong có tốt hơn mà hợp đồng vẫn giữ nguyên không?** Nếu có, phần đó là refactoring.

Đây là các câu hỏi phục vụ giao tiếp và review, không phải bộ quy tắc loại trừ tuyệt đối: một diff có thể đáp ứng nhiều câu hỏi cùng lúc.

## 6. Các trường hợp dễ nhầm lẫn

**“Đổi tên hàm và sửa luôn một điều kiện.”** Đổi tên là refactoring; đổi kết quả điều kiện theo quy tắc đã có là bug fix. Việc nằm trong cùng một commit không biến cả hai thành refactoring.

**“Gộp hai đoạn Duplicate Code nhưng một bên dùng ngưỡng khác.”** Nếu khác biệt phản ánh hai chính sách hợp lệ, việc gộp và dùng chung một ngưỡng làm thay đổi hành vi đúng. Cần mô hình hóa sự khác biệt, ví dụ tham số hoặc hai chính sách riêng, trước khi trích xuất phần thật sự chung.

**“Thay thuật toán nhưng kết quả vẫn đúng.”** Nếu mục tiêu là giảm thời gian/truy vấn, đó chủ yếu là optimization. Nếu mục tiêu là chia trách nhiệm cho dễ hiểu và việc cải thiện thời gian chỉ là hệ quả, có thể mô tả là refactoring kèm tác động hiệu năng đã đo.

**“Bỏ bớt log để nhanh hơn.”** Nếu log chỉ là chi tiết nội bộ không có cam kết, có thể là tối ưu. Nhưng nếu log đang phục vụ kiểm toán, cảnh báo, phát hiện gian lận hoặc hợp đồng quan sát của hệ thống, việc xóa log là thay đổi hành vi cần được phê duyệt.

**“Test cũ xanh nhưng khách hàng báo sai.”** Test xanh chỉ phản ánh mức bao phủ và kỳ vọng đã viết. Cần kiểm tra lại đặc tả, dữ liệu, môi trường và trường hợp biên; không dùng test xanh làm bằng chứng cuối cùng rằng không có bug.

**“Thay đổi nhỏ chỉ một hằng số.”** Nếu hằng số quyết định chính sách nghiệp vụ, có thể là requirement change với tác động lớn. Nếu hằng số sửa giá trị đã triển khai nhầm so với chính sách cũ, có thể là bug fix. Nếu hằng số là kích thước batch để giảm tải và không đổi hợp đồng, có thể là optimization.

**“Đổi cấu trúc cơ sở dữ liệu và di chuyển dữ liệu.”** Tách bảng hoặc thay quan hệ có thể phục vụ refactoring, nhưng migration phải giữ bất biến dữ liệu và tính tương thích của các phiên bản đang chạy. Nếu từ đó bổ sung thông tin bắt buộc mới, còn có requirement change.

## 7. Thực hành tự phân loại

Hãy gắn nhãn mục tiêu chính và giải thích bằng **bằng chứng**:

| Tình huống | Phân loại phù hợp | Vì sao? |
| --- | --- | --- |
| Đặt tên cho các giá trị phí ship và tách phép tính thành hàm nhỏ, kết quả giữ nguyên | **Refactoring** | Chỉ cải thiện khả năng đọc/bảo trì; có thể dùng test tương đương. |
| Sửa mốc `> 500_000` thành `>= 500_000` vì tài liệu cũ đã ghi “từ 500.000đ” | **Bug fixing** | Sửa kết quả biên sai so với hợp đồng đang có. |
| Tạo chỉ mục khách hàng để thay hàng nghìn lần `Array.find`, bảo toàn kết quả | **Optimization** | Mục tiêu là giảm chi phí tính toán; cần benchmark và test tương đương. |
| Từ tháng sau, chính sách miễn phí giao tiêu chuẩn đổi từ 500.000đ lên 600.000đ | **Requirement change** | Hợp đồng nghiệp vụ được cập nhật có chủ đích. |
| Tách lớp xử lý thanh toán vì *Large Class*, đồng thời sửa lỗi hoàn tiền | **Hỗn hợp: refactoring + bug fixing** | Một phần tổ chức lại trách nhiệm, một phần làm đổi kết quả vốn đang sai. |
| Chuyển kết quả API từ danh sách sang phân trang để hỗ trợ yêu cầu mới | **Requirement change**, có thể kèm optimization | Caller phải xử lý hợp đồng mới dù hệ thống có thể nhanh hơn. |

### Bài tập suy nghĩ

Một nhóm thấy *Shotgun Surgery*: thay ngưỡng miễn phí giao hàng phải sửa ở checkout, email xác nhận và báo cáo. Nhóm đề xuất đưa chính sách vào một nguồn cấu hình chung và đồng thời đổi ngưỡng từ 500.000đ lên 600.000đ.

**Câu hỏi:** Công việc này gồm những loại thay đổi nào? Test tối thiểu cần tập trung vào đâu?

**Gợi ý đáp án:** Tập trung chính sách về một nguồn là refactoring nhằm giảm điểm phải sửa; đổi ngưỡng là requirement change. Cần kiểm tra các trường hợp 499.999đ, 500.000đ, 550.000đ, 600.000đ, các phương thức giao hàng, việc các kênh cùng sử dụng một chính sách, thời điểm có hiệu lực và đơn hàng phát sinh trước/sau chuyển đổi. Nếu phát hiện từ trước email đã hiển thị phí khác checkout, đó còn là bug fixing với test tái hiện riêng.

## 8. Ghi nhớ khi học Code Smell

- **Smell chỉ gợi ý nguy cơ thiết kế**: Long Method, Large Class hay Duplicate Code chưa đủ để kết luận cần thay đổi nghiệp vụ hoặc có lỗi.
- **Refactoring có bất biến quan trọng là hành vi đã cam kết**; test bảo toàn hành vi phải bao gồm cả tình huống biên và tác động phụ liên quan.
- **Bug fix sửa độ lệch giữa hành vi thực tế và hợp đồng đã có**; **requirement change sửa chính hợp đồng mong đợi**. Cần biết yêu cầu nào có hiệu lực, từ khi nào.
- **Optimization cần đo lường và cân nhắc đánh đổi**, đặc biệt khi thêm cache, chỉ mục hoặc xử lý song song.
- **Tách mục tiêu và bằng chứng trong từng thay đổi** giúp review, kiểm thử, rollback và truy vết sự cố rõ ràng hơn. Không refactor theo công thức chỉ vì một chỉ số hoặc tên code smell xuất hiện.

Khi đứng trước một đoạn mã có mùi thiết kế, hãy bắt đầu bằng hai câu hỏi: **“Hệ thống đang làm gì, và hợp đồng yêu cầu nó phải làm gì?”** Sau đó mới quyết định cần bảo toàn hành vi để tái cấu trúc, sửa một sai lệch, đo một điểm nghẽn hay thực hiện một yêu cầu mới.
