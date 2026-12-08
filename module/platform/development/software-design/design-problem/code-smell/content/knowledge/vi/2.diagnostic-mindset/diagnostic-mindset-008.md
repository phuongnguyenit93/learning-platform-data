# Đánh giá bối cảnh mã sinh, mã tương thích và mã có ràng buộc hiệu năng

Một đoạn mã dài, trùng lặp hoặc phụ thuộc phức tạp có thể là **code smell**: dấu hiệu cần điều tra về trách nhiệm thiết kế và khả năng bảo trì. Nhưng nếu đoạn mã đó do công cụ tự sinh, tồn tại để giữ tương thích với khách hàng cũ, hoặc được tối ưu cho đường chạy cực kỳ nhạy cảm về hiệu năng, cách xử lý sẽ khác nhiều so với mã nghiệp vụ thông thường.

Bài học thuộc chương **Tư duy chẩn đoán** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu của module là nhận diện các dấu hiệu như **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery**, xác minh chúng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này tập trung vào một năng lực then chốt: **trước khi sửa mã có vẻ "xấu", phải biết ai sở hữu mã, những hợp đồng nào cần giữ và tác động của thay đổi có thể đo bằng gì**.

## 1. Vì sao bối cảnh có thể làm thay đổi kết luận?

Code smell là **giả thuyết về nguy cơ**, không phải một lỗi đã được chứng minh. Một cảnh báo tự động có thể đúng về hình thức nhưng thiếu thông tin về lý do tồn tại của mã.

Ví dụ:

- Bộ sinh mã OpenAPI có thể tạo hàng trăm phương thức truy cập HTTP gần giống nhau. Cấu trúc này có vẻ là **Duplicate Code** hoặc **Large Class**, nhưng mỗi lần sinh lại, mọi chỉnh sửa trực tiếp trong file đầu ra có thể bị ghi đè.
- Một API giữ tên hàm cũ trong nhiều năm có vẻ trùng với API mới. Xóa hàm cũ có thể làm hỏng chương trình đang phụ thuộc vào chữ ký, đường dẫn HTTP, định dạng dữ liệu hoặc hành vi lỗi cũ.
- Một vòng lặp tính toán được viết tường minh, có các bước gần giống nhau, có thể tránh cấp phát bộ nhớ trên đường chạy nóng. Việc gộp nó thành nhiều abstraction hoặc chuỗi xử lý collection có thể khiến hiệu năng giảm.

Ba ví dụ này không có nghĩa là mã sinh, mã tương thích hay mã tối ưu hiệu năng được miễn đánh giá chất lượng. Chúng có **ràng buộc riêng** khiến việc chẩn đoán cần thêm bằng chứng.

| Bối cảnh | Câu hỏi đầu tiên | Rủi ro nếu refactor máy móc |
| --- | --- | --- |
| **Mã sinh** (generated code) | Đâu là *nguồn chân lý* tạo ra file này? | Mất thay đổi khi sinh lại, lệch với schema/spec, gây xung đột khi nâng phiên bản generator |
| **Mã tương thích** (compatibility code) | Những người dùng hoặc thành phần nào đang phụ thuộc vào hợp đồng cũ? | Phá API/ABI, dữ liệu cũ không đọc được, thay đổi ý nghĩa hoặc lỗi trả về |
| **Mã có ràng buộc hiệu năng** | Tác vụ nào có giới hạn đo được, và đoạn mã có thực sự nằm trên đường chạy quan trọng? | Tăng độ trễ, CPU, cấp phát, bộ nhớ hoặc giảm thông lượng dù mã gọn hơn |

Ba bối cảnh **có thể cùng tồn tại**. Ví dụ, một thư viện client được sinh tự động phải giữ tương thích với API phiên bản cũ, trong khi phần mã hóa/giải mã của thư viện lại nằm trong đường chạy tần suất cao. Khi đó, phải kiểm tra cả ba loại ràng buộc.

## 2. Bộ câu hỏi chẩn đoán trước khi đụng vào mã

Trước khi quyết định Extract Method, Extract Class, Move Method hay gộp mã trùng lặp, hãy ghi rõ:

1. **Nguồn gốc:** đoạn mã do người viết, do generator tạo ở mỗi lần build, hay được sinh một lần rồi trở thành mã do nhóm quản lý? Đường thay đổi chính thức là ở đâu?
2. **Quyền sở hữu:** nhóm mình có được sửa file trực tiếp không? Có extension point, cấu hình, schema, template hoặc lớp bao được hỗ trợ không?
3. **Hợp đồng phải giữ:** chữ ký công khai, ABI, thứ tự xử lý, ngoại lệ, kiểu dữ liệu, định dạng lưu trữ, giao thức, kết quả hay thời gian đáp ứng?
4. **Bằng chứng chi phí:** smell đã gây lỗi, làm chậm thay đổi hoặc tăng rủi ro như thế nào? Có ví dụ trong PR, bug, test hoặc số liệu đo không?
5. **Cách xác minh:** sẽ kiểm tra điều gì để biết thay đổi giữ nguyên hành vi và cải thiện thực sự?

Một quyết định hợp lý phải nêu được cả **điều cần cải thiện** và **điều không được phép làm hỏng**. Ví dụ: "Giảm nguy cơ xử lý sai phản hồi lỗi trong client" là mục tiêu; "vẫn tái sinh được client và vẫn giữ hợp đồng HTTP" là ràng buộc.

## 3. Bối cảnh 1: mã do công cụ sinh

### 3.1. Nhận diện mã sinh và nguồn chân lý

Mã sinh xuất hiện từ nhiều nguồn:

- Trình biên dịch, công cụ tạo binding hoặc serializer;
- OpenAPI/Swagger, Protocol Buffers, GraphQL code generation;
- ORM, schema database, công cụ tạo client SDK;
- Công cụ tạo parser, lexer hoặc bộ mô tả giao thức;
- Công cụ dựng mã giao diện hoặc tài nguyên từ template.

Dấu hiệu hữu ích là chú thích như "generated, do not edit", annotation của generator, cấu hình build và khả năng **tái tạo cùng đầu ra từ đầu vào đã lưu**. Chỉ nhìn tên thư mục hoặc một dòng chú thích chưa đủ kết luận; đôi khi file được tạo một lần nhưng đã chuyển sang chế độ bảo trì thủ công.

Hãy phân biệt ba lớp:

| Lớp | Ví dụ | Nơi thường nên thay đổi |
| --- | --- | --- |
| **Đầu vào sinh mã** | Schema, OpenAPI spec, file giao thức, template | Chỉnh spec/template khi cấu trúc sinh ra chưa đúng với hợp đồng cần có |
| **Công cụ sinh** | Generator, plugin, cấu hình, phiên bản | Sửa generator/config hoặc nâng phiên bản có kiểm soát khi lỗi xuất phát từ quy tắc sinh |
| **Đầu ra được sinh** | SDK, DTO, parser, mã ánh xạ | Thường tái sinh rồi kiểm chứng; tránh vá tay nếu lần build sau sẽ ghi đè |

Một smell trong file đầu ra không tự động đồng nghĩa với lỗi trong generator. Một số khối lặp có chủ đích để tạo mã độc lập, dễ biên dịch hoặc thuận tiện cho compiler/JIT. Ngược lại, **mã sinh vẫn có thể chứa bug, lỗ hổng bảo mật hoặc cấu trúc gây chi phí vận hành**. Khi có bằng chứng, hãy xử lý tại tầng có khả năng duy trì thay đổi lâu dài.

### 3.2. Ví dụ: client API sinh ra nhiều lớp và phương thức giống nhau

Giả sử một SDK được sinh từ OpenAPI có các lớp truy cập đơn hàng, khách hàng và hóa đơn. Công cụ phân tích báo **Large Class** và **Duplicate Code** vì mỗi phương thức đều xây URL, gắn header, gửi request và chuyển lỗi. Nhóm ứng dụng chỉ muốn chuyển một quy tắc xử lý dữ liệu sang vị trí dễ kiểm thử.

Nếu đây là mã sinh lại ở mỗi lần build, sửa trực tiếp hàm request sẽ rất dễ bị mất. Một cách tiếp cận phù hợp là **đặt quy tắc nghiệp vụ ở lớp mã do ứng dụng sở hữu**, chỉ dùng generated client để giao tiếp.

Ví dụ TypeScript minh họa:

~~~ts
// Hợp đồng giả định của client do công cụ sinh:
type OrderDto = {
  order_id: string;
  total_cents: number;
  status: "OPEN" | "PAID";
};

interface GeneratedOrdersApi {
  getOrder(input: { orderId: string }): Promise<OrderDto>;
}

// Mã ứng dụng tự quản lý:
type OrderView = {
  id: string;
  totalCents: number;
  isPaid: boolean;
};

async function loadOrderView(
  api: GeneratedOrdersApi,
  id: string
): Promise<OrderView> {
  const dto = await api.getOrder({ orderId: id });
  return {
    id: dto.order_id,
    totalCents: dto.total_cents,
    isPaid: dto.status === "PAID",
  };
}
~~~

Ở đây, **Adapter/Wrapper** biến dữ liệu từ SDK thành mô hình ứng dụng. Khi SDK được tái sinh, phần xử lý nghiệp vụ vẫn ở nơi nhóm kiểm soát. Nhưng nếu lỗi nằm trong cách generator dựng URL hoặc ánh xạ status, wrapper chỉ là biện pháp tạm; cần sửa schema, template, cấu hình hoặc báo lỗi cho tác giả generator.

### 3.3. Kiểm chứng thay đổi với mã sinh

Quy trình tối thiểu nên gồm:

1. Xác định phiên bản generator và các đầu vào dùng để sinh mã.
2. Chạy lại quá trình sinh trên cùng đầu vào trong môi trường kiểm soát, rồi xem **diff** đầu ra; nếu dự án yêu cầu build tái lập, đầu ra không nên biến động vô cớ.
3. Chạy kiểm thử biên dịch, kiểm thử serialization/protocol và integration/contract test ở các điểm sử dụng.
4. Với nâng phiên bản generator, kiểm tra phần thay đổi rộng hơn dự tính, đặc biệt các kiểu dữ liệu, cách biểu diễn giá trị null, thứ tự trường và hành vi lỗi.
5. Nếu quyết định loại bớt cảnh báo static analysis ở các file sinh, giới hạn phạm vi và giữ kiểm thử cho mã sinh; **bỏ qua cảnh báo định dạng không đồng nghĩa bỏ qua lỗi chức năng hoặc bảo mật**.

**Câu hỏi chốt:** thay đổi nằm ở đâu để sau lần sinh mã tiếp theo, cách sửa vẫn có hiệu lực?

## 4. Bối cảnh 2: mã tồn tại để giữ tương thích

### 4.1. "Trùng lặp" có thể là một hợp đồng đang được sử dụng

Mã tương thích cho phép phiên bản mới tiếp tục phục vụ ứng dụng cũ, dữ liệu cũ hoặc hệ thống tích hợp chưa nâng cấp. Nó có thể tồn tại dưới dạng endpoint cũ, phương thức đánh dấu deprecated, adapter chuyển định dạng, cờ cấu hình, nhánh xử lý dữ liệu lịch sử hoặc bộ chuyển đổi giao thức.

Vì vậy, một wrapper chỉ có vài dòng và gần giống API mới có thể là **bề mặt hợp đồng cố ý giữ lại**. Xóa nó để giảm Duplicate Code có thể khiến người gọi không biên dịch được hoặc ứng dụng đã triển khai không hoạt động.

Tương thích có nhiều tầng:

| Loại tương thích | Điều cần giữ | Ví dụ cách kiểm chứng |
| --- | --- | --- |
| **Mã nguồn/API** | Tên hàm, tham số, kiểu trả về, đường dẫn endpoint công khai | Biên dịch bộ ví dụ/client cũ, API contract test |
| **Nhị phân/ABI** | Chữ ký nhị phân, ký hiệu được export, quy ước gọi, bố cục đối tượng khi có ràng buộc | Dùng công cụ kiểm tra ABI và chạy consumer đã biên dịch với bản cũ; đặc biệt quan trọng với Java/JVM và thư viện native |
| **Dữ liệu và giao thức** | Schema, tag/field id, mã lỗi, tên trường, định dạng và bản ghi lịch sử | Test đọc dữ liệu cũ, schema compatibility check, consumer-driven contract test |
| **Ngữ nghĩa/hành vi** | Thứ tự xử lý, ngoại lệ, làm tròn, mặc định, tác dụng phụ mà client dựa vào | Golden tests, characterization tests, end-to-end test qua cả phiên bản cũ/mới |
| **Vận hành/triển khai** | Tương tác giữa phiên bản server và client trong giai đoạn chuyển đổi | Test rolling deployment, khả năng rollback, theo dõi lỗi theo phiên bản |

Giữ nguyên chữ ký hàm **không đủ** để giữ tương thích ngữ nghĩa. Ví dụ, endpoint vẫn trả HTTP 200 nhưng đổi một trường số tiền từ đơn vị nhỏ nhất sang đơn vị tiền chính là thay đổi nguy hiểm. Tương tự, trong Java, một thay đổi có thể khiến source code biên dịch lại được nhưng phá client nhị phân chưa biên dịch lại.

### 4.2. Ví dụ: giữ API cũ và chuyển logic về một điểm

Giả sử hệ thống từng công khai hàm nhận đối tượng khách hàng, còn API mới chỉ nhận định danh khách hàng. Có thể giữ hàm cũ làm **compatibility facade**, và tập trung logic tính hóa đơn ở một nơi.

~~~ts
type Customer = { id: string; name: string };
type Invoice = { customerId: string; totalCents: number };

function createInvoice(
  customerId: string,
  totalCents: number
): Invoice {
  return { customerId, totalCents };
}

// API cũ vẫn được export để client hiện tại không bị vỡ.
/** @deprecated Ưu tiên createInvoice. */
export function createInvoiceForCustomer(
  customer: Customer,
  totalCents: number
): Invoice {
  return createInvoice(customer.id, totalCents);
}

// API mới.
export { createInvoice };
~~~

Đoạn code chỉ minh họa **tương thích API ở mức TypeScript/JavaScript**. Đối với thư viện Java hoặc native, phải xét thêm ABI và cách phân phối bản build. Nếu API cũ có hành vi riêng với giá trị null, lỗi hoặc mặc định, facade cần giữ đúng các hành vi đã cam kết; không nên tự cho rằng gọi API mới luôn tương đương.

Có thể thêm **contract tests** cho cả hai đầu vào:

~~~ts
import { expect, it } from "vitest";
import {
  createInvoice,
  createInvoiceForCustomer,
} from "./invoice";

it("API cu tiep tuc cho ket qua nhu cam ket", () => {
  const customer = { id: "c-1", name: "An" };
  expect(createInvoiceForCustomer(customer, 12_500)).toEqual({
    customerId: "c-1",
    totalCents: 12_500,
  });
  expect(createInvoice("c-1", 12_500)).toEqual({
    customerId: "c-1",
    totalCents: 12_500,
  });
});
~~~

Nếu quyết định bỏ API cũ, đó là **thay đổi hợp đồng** cần một kế hoạch di chuyển, thay vì refactoring thuần túy. Thường cần biết ai còn sử dụng, phát thông báo deprecation, định nghĩa thời điểm ngừng hỗ trợ phù hợp chính sách phiên bản, hỗ trợ di chuyển và quan sát mức sử dụng thực tế.

### 4.3. Khi nào code smell trong mã tương thích đáng xử lý?

Không phải mọi nhánh tương thích đều nên giữ nguyên vô thời hạn. Cần điều tra khi:

- Nhiều endpoint cũ và mới sao chép cùng một quy tắc khiến kết quả lệch nhau;
- Mỗi thay đổi nhỏ phải sửa đồng thời nhiều adapter (**Shotgun Surgery**);
- Các điều kiện theo phiên bản chồng chéo, khó xác định đường xử lý được dùng;
- Việc giữ compatibility layer làm tăng đáng kể lỗi hồi quy hoặc độ phức tạp triển khai;
- Số consumer cũ đã giảm và có kế hoạch kết thúc hỗ trợ được chấp thuận.

Giải pháp có thể là **tập trung nghiệp vụ vào core chung** nhưng vẫn giữ adapter/route cũ, thay thế nhiều nhánh bằng bảng ánh xạ phiên bản hoặc thiết kế lại ranh giới giao thức. Đừng gộp hai hành vi chỉ vì cú pháp tương tự nếu hai phiên bản **cố ý có semantics khác nhau**.

**Câu hỏi chốt:** mình đang cải thiện cấu trúc nội bộ, hay đang vô tình thay đổi lời hứa với người dùng và hệ thống khác?

## 5. Bối cảnh 3: mã có ràng buộc hiệu năng

### 5.1. Khả năng đọc tốt phải đi cùng yêu cầu vận hành

Trong những đường chạy nóng (*hot path*), một đoạn mã có thể được viết tường minh hoặc giữ ít abstraction hơn nhằm hạn chế cấp phát, tránh gọi qua tầng trung gian, cải thiện tính cục bộ bộ nhớ hoặc cho phép compiler tối ưu. Vì thế, một phần **Long Method** hoặc **Duplicate Code** có thể phản ánh quyết định hiệu năng được cân nhắc.

Nhưng cũng không được coi lời giải thích "để nhanh" là bằng chứng. Phải xác định:

- **Giới hạn cần đạt:** độ trễ p95/p99, thông lượng, thời gian CPU, bộ nhớ đỉnh, số lần cấp phát hoặc thời gian GC;
- **Tải thực:** kích thước dữ liệu, tần suất gọi, mẫu đầu vào, mức đồng thời, loại thiết bị hoặc môi trường triển khai;
- **Vị trí nút thắt:** profiler/trace chỉ ra phần mã này thực sự đáng kể đến đâu;
- **Kết quả so sánh:** trước và sau thay đổi, cùng workload và cấu hình tương đương.

Hiệu năng là thuộc tính **phụ thuộc môi trường và tải**, không thể kết luận chỉ từ số dòng hay một microbenchmark chạy một lần.

### 5.2. Ví dụ: xử lý collection trong đường chạy nóng

Giả sử hệ thống tổng hợp số tiền từ hàng trăm nghìn mục. Hai cách viết có cùng mục tiêu nghiệp vụ:

~~~ts
type Line = { eligible: boolean; amountCents: number };

// Tạo một mảng trung gian từ filter trước khi reduce.
function totalWithArrayOps(lines: readonly Line[]): number {
  return lines
    .filter((line) => line.eligible)
    .reduce((sum, line) => sum + line.amountCents, 0);
}

// Duyệt một lần, không cần mảng trung gian.
function totalWithLoop(lines: readonly Line[]): number {
  let total = 0;
  for (const line of lines) {
    if (line.eligible) {
      total += line.amountCents;
    }
  }
  return total;
}
~~~

Cả hai dễ đọc ở mức riêng của chúng. Trong nhiều triển khai, phiên bản dùng vòng lặp tránh được mảng trung gian do **filter** tạo ra, nhưng điều đó **không chứng minh** nó luôn nhanh hơn: engine JavaScript, kiểu dữ liệu, kích thước mảng, tối ưu JIT và mẫu gọi đều ảnh hưởng kết quả. Cũng cần kiểm thử tính tương đương với mảng rỗng, số tiền âm (nếu miền nghiệp vụ cho phép), số lớn và dữ liệu biên.

Nếu mã thật gồm một vòng lặp dài cùng nhiều nhánh nghiệp vụ, hướng cải thiện có thể là:

1. Tách **quyết định nghiệp vụ** hoặc cấu hình ra khỏi vòng lặp nếu điều đó giữ nguyên hành vi;
2. Giữ phần duyệt tối thiểu ở hot path nếu profiler cho thấy cần thiết;
3. Thêm test cho quy tắc và chạy benchmark/integration performance test cho đường chạy nóng;
4. Chỉ chấp nhận thay đổi khi các chỉ tiêu quan trọng không bị suy giảm ngoài giới hạn cho phép.

Nói cách khác, đôi khi có thể **refactor logic bên ngoài đường chạy nóng** và cố ý giữ một đoạn code ít trừu tượng hơn bên trong đường chạy nóng. Đó là một quyết định cần tài liệu hóa bằng kết quả đo, không phải miễn trừ tùy tiện.

### 5.3. Đo hiệu năng sao cho kết quả có ý nghĩa

Một phép đo đáng tin cậy cần gắn với yêu cầu của hệ thống:

| Việc cần làm | Lý do |
| --- | --- |
| Xác định mục tiêu cụ thể, chẳng hạn p99 không vượt ngưỡng SLO đã thống nhất | Tránh tối ưu chỉ vì "cảm giác chậm" |
| Dùng profiler, trace hoặc telemetry để xác định nút thắt | Không tiêu thời gian vào chỗ không đáng kể |
| Chọn tập dữ liệu và tải giống thực tế, gồm các ca biên | Kết quả trên mảng 10 phần tử có thể không đại diện cho tải lớn |
| Kiểm soát phiên bản runtime, cấu hình, phần cứng và trạng thái cache | Giảm sai lệch giữa trước và sau |
| Warm-up phù hợp với runtime JIT; đo lặp lại và xem độ phân tán | Tránh diễn giải một lần đo nhiễu |
| Theo dõi cả độ trễ phân vị, throughput, CPU, phân bổ bộ nhớ và GC khi liên quan | Một cải thiện về trung bình có thể làm tệ hơn độ trễ đuôi |
| Giữ test hành vi và kiểm thử tải tích hợp | Bản tối ưu vẫn phải tính đúng và hoạt động đúng dưới tải |

Ví dụ, nhóm đo thấy **p99 tăng từ 80 ms lên 110 ms** dưới cùng tải sau khi trích xuất một lớp xử lý chung. Nếu ngưỡng p99 của luồng là 100 ms, thay đổi không đạt yêu cầu, dù số dòng và số cảnh báo smell có giảm. Các con số chỉ là **tình huống minh họa**, không phải ngưỡng mặc định áp dụng cho mọi dự án.

Đừng vội kết luận nguyên nhân do abstraction mới nếu không có profiler, dấu vết cấp phát hoặc thử nghiệm cô lập: khác biệt có thể đến từ cache, GC, scheduler hoặc nhiễu môi trường. Mục tiêu là tìm và xử lý **nguyên nhân thật**.

**Câu hỏi chốt:** bằng chứng đo nào cho thấy cấu trúc hiện tại là cần thiết, và bằng chứng nào xác nhận bản refactor vẫn đạt mục tiêu?

## 6. Cùng một code smell, ba cách đọc theo bối cảnh

| Code smell | Trong mã sinh | Trong mã tương thích | Trong mã nhạy cảm hiệu năng |
| --- | --- | --- | --- |
| **Long Method** | Có thể là parser/serializer do template sinh; kiểm tra generator và đầu vào | Có thể xử lý nhiều trường hợp dữ liệu cũ; kiểm tra ca tương thích trước khi tách | Có thể là vòng lặp tránh cấp phát; đo hot path và tác động của lời gọi phụ |
| **Large Class** | Có thể là client gồm nhiều endpoint sinh theo schema; xem cấu hình chia API | Có thể là facade giữ nhiều bề mặt cũ; cân nhắc điều hướng sang core chung | Có thể gom dữ liệu để tăng tính cục bộ; đo bộ nhớ/cache trước khi tách |
| **Duplicate Code** | Có thể xuất phát từ một template lặp; sửa template nếu thật sự gây hại | Có thể là hai phiên bản cố ý khác semantics; chỉ gộp phần thực sự bất biến | Có thể giảm chi phí abstraction hoặc tối ưu compiler; xác minh bằng benchmark |
| **Feature Envy** | Mapping DTO thường phải đọc nhiều trường; có thể đặt tại adapter ứng dụng | Adapter có thể chuyển dữ liệu giữa mô hình cũ và mới; kiểm tra ranh giới dữ liệu | Truy cập dữ liệu liền nhau có thể nhằm cache locality; đo chi phí di chuyển hành vi |
| **Shotgun Surgery** | Thay nhiều file sinh có thể là kết quả bình thường của *một* thay đổi schema | Một yêu cầu phải sửa nhiều version handler có thể là nợ kỹ thuật thật | Thay nhiều biến thể tối ưu có thể gây chi phí đồng bộ; thử đưa quy tắc chung ra ngoài hot path |

Đặc biệt lưu ý **Shotgun Surgery**: nếu sửa một schema rồi tái sinh 50 file, số file thay đổi tự nó chưa chứng minh thiết kế kém. Điều cần xem là **người phát triển phải tự sửa bao nhiêu nơi độc lập**, thay đổi có dễ thiếu sót không, và nguồn chân lý có rõ ràng không.

Tương tự, **Duplicate Code** cần phân biệt trùng cú pháp với trùng **lý do thay đổi**. Hai nhánh chỉ giống nhau hôm nay có thể cần tiến hóa độc lập vì hợp đồng phiên bản hoặc ràng buộc hiệu năng khác nhau.

## 7. Quy trình chẩn đoán và chọn hành động

~~~mermaid
flowchart TD
    A["Phát hiện code smell"] --> B["Xác định nguồn gốc, chủ sở hữu và tác động thực tế"]
    B --> C{"Mã được sinh từ nguồn khác?"}
    C -- "Có" --> D["Xem spec, template, generator và cơ chế mở rộng"]
    C -- "Không hoặc chưa rõ" --> E["Xem hợp đồng và người dùng hiện có"]
    D --> E
    E --> F{"Có ràng buộc tương thích?"}
    F -- "Có" --> G["Định nghĩa contract tests và kế hoạch phiên bản"]
    F -- "Không" --> H["Xác định test hành vi"]
    G --> I["Kiểm tra SLO, profiler và hot path"]
    H --> I
    I --> J{"Có ràng buộc hiệu năng đã đo?"}
    J -- "Có" --> K["Lập baseline và phép thử hiệu năng"]
    J -- "Không" --> L["Đánh giá lợi ích refactor và mức rủi ro"]
    K --> L
    L --> M{"Giá trị cải thiện có đủ bằng chứng?"}
    M -- "Có" --> N["Chọn thay đổi nhỏ nhất xử lý nguyên nhân"]
    M -- "Chưa" --> O["Ghi giả thuyết, theo dõi và đánh giá lại"]
    N --> P["Kiểm tra tái sinh, tương thích, hành vi và hiệu năng liên quan"]
    P --> Q{"Thỏa tất cả ràng buộc?"}
    Q -- "Có" --> R["Chấp nhận và ghi quyết định"]
    Q -- "Không" --> S["Điều chỉnh hoặc hoàn tác thay đổi"]
~~~

Trong thực tế, có thể làm theo sáu bước:

**Bước 1 — Mô tả smell bằng bằng chứng cụ thể.** Ví dụ: "ba adapter cùng chuyển mã lỗi, đã từng bỏ sót một phiên bản", thay vì chỉ ghi "có Duplicate Code". Đánh giá tần suất thay đổi, nguy cơ hồi quy và chi phí của những lần sửa trước.

**Bước 2 — Xác định đường thay đổi hợp lệ.** Với mã sinh: spec/template/generator hay wrapper? Với mã tương thích: thành phần nào sở hữu API cũ? Với mã hiệu năng: phần nào thực sự nằm trên hot path?

**Bước 3 — Ghi lại các bất biến.** Kết quả và tác dụng phụ cần giữ; dữ liệu cũ cần đọc; hợp đồng client; giới hạn latency/throughput/bộ nhớ. Không thể kiểm chứng nếu chưa nêu được điều kiện thành công.

**Bước 4 — Tạo baseline.** Test hành vi hiện tại và tình huống biên; contract tests với consumer cũ; ảnh chụp kết quả sinh mã; số liệu hiệu năng trên tải đại diện khi có ràng buộc.

**Bước 5 — Chọn thay đổi nhỏ nhất có ích.** Ví dụ: chỉnh template sinh mã, tạo adapter, giữ facade deprecated, Extract Function cho nghiệp vụ hoặc giảm cấp phát ở hot path. Đặt thay đổi cấu trúc tách khỏi thay đổi yêu cầu nghiệp vụ.

**Bước 6 — So sánh với baseline và ghi quyết định.** Chạy test phù hợp, kiểm tra diff khi tái sinh, xác nhận contract và đo lại hiệu năng. Nếu chưa đạt, sửa cách tiếp cận hoặc giữ mã hiện tại kèm ghi chú vì sao.

### Mẫu ghi nhận quyết định ngắn

> **Dấu hiệu:** Duplicate Code ở hai đường chuyển đổi dữ liệu.  
> **Nguồn gốc:** Một phần nằm trong SDK sinh tự động.  
> **Ràng buộc:** Client cũ vẫn gửi trường legacy; p99 xử lý phải đạt SLO đã thống nhất.  
> **Bằng chứng:** Đã có PR cập nhật thiếu một nhánh; profiler cho thấy phần chuyển đổi chiếm tỷ lệ đáng kể của hot path.  
> **Giải pháp thử:** Đặt quy tắc chung ở adapter do ứng dụng sở hữu, giữ hành vi cũ ở boundary, không chỉnh file sinh.  
> **Điều kiện chấp nhận:** Tái sinh SDK không mất thay đổi; test tương thích và hành vi đạt; p99 và bộ nhớ không vượt ngân sách.

Một ghi nhận như vậy giúp người sau hiểu vì sao có chỗ được refactor và có chỗ được giữ nguyên, tránh việc công cụ phân tích hoặc một lần dọn dẹp mã xóa mất quyết định có chủ đích.

## 8. Ba tình huống thực hành

### Tình huống A — Large Class trong SDK được sinh

**Quan sát:** class client có 4.000 dòng, chứa nhiều endpoint và lớp ánh xạ phản hồi. Static analyzer đánh dấu Large Class, Long Method và Duplicate Code.

**Cần xác minh:** file có tái sinh không; class được tạo từ spec nào; generator có hỗ trợ chia API theo nhóm không; mã này gây chi phí bảo trì hay chỉ làm tăng số dòng đầu ra; có vấn đề build, kiểm thử hay vận hành thực tế không.

**Hành động có cơ sở:** nếu lỗi do cách generator gom endpoint và có tác động, thử điều chỉnh cấu hình/template ở nguồn rồi sinh lại, chạy test API. Nếu vấn đề chỉ nằm ở báo cáo lint gây nhiễu, có thể cấu hình phân tích riêng cho generated code, nhưng vẫn duy trì kiểm tra chức năng và bảo mật. Không tự chia thủ công class được sinh ở mỗi build.

### Tình huống B — Duplicate Code giữa API v1 và v2

**Quan sát:** hai endpoint trả về dữ liệu gần giống nhau, nhưng v1 giữ đơn vị tiền cũ và tên trường cũ. Nhóm muốn xóa v1 để hết mã lặp.

**Cần xác minh:** còn consumer v1 nào; sự khác nhau có phải yêu cầu hợp đồng hay lỗi kỹ thuật; có số liệu sử dụng và lịch hỗ trợ phiên bản không; rollback có thể gây hỏng client hay không.

**Hành động có cơ sở:** tập trung phần tính toán chung vào core, giữ hai lớp ánh xạ v1/v2 riêng ở boundary. Viết contract tests cho từng phiên bản. Chỉ loại bỏ v1 khi có quyết định thay đổi hợp đồng và kế hoạch di chuyển, không xem việc loại bỏ v1 đơn thuần là refactoring.

### Tình huống C — Long Method trên đường xử lý thông lượng cao

**Quan sát:** một hàm xử lý batch dài 150 dòng, có nhiều vòng lặp và ít abstraction. Người đọc khó xác định quy tắc lọc dữ liệu, nhưng tài liệu cũ ghi "viết như vậy để nhanh".

**Cần xác minh:** profiler có chỉ ra đoạn này là nút thắt không; test có bao phủ logic lọc không; khác biệt hiệu năng giữa bản hiện tại và bản chia nhỏ là bao nhiêu trên tải đại diện; yêu cầu latency và bộ nhớ cụ thể là gì.

**Hành động có cơ sở:** tách những quy tắc nghiệp vụ thuần sang phần có thể test, giữ vòng lặp xử lý dữ liệu tường minh nếu phép đo cho thấy cần thiết. Chạy lại benchmark, test chức năng và test tải. Nếu bản mới làm xấu p99 hoặc tăng bộ nhớ vượt ngân sách, điều chỉnh hoặc hoàn tác, đồng thời tài liệu hóa lý do.

## 9. Sai lầm thường gặp

**"Mã sinh thì bỏ qua mọi cảnh báo."** Không đúng. Nhiều cảnh báo style có thể ít giá trị khi áp cho đầu ra sinh, nhưng lỗi serialize, lộ dữ liệu, code injection hoặc cấu hình bảo mật vẫn phải được xử lý tại nguồn sinh thích hợp.

**"Cứ thấy hai phiên bản giống nhau thì gộp ngay."** Hai phiên bản có thể trông giống hôm nay nhưng có lịch phát triển và nghĩa vụ tương thích khác nhau. Chỉ gom phần có cùng lý do thay đổi; giữ rõ tầng adapter và test cho từng hợp đồng.

**"Đánh dấu deprecated là xong."** Deprecated là tín hiệu hướng dẫn di chuyển, không đảm bảo consumer đã ngừng gọi. Cần đo sử dụng nếu có thể, cung cấp lộ trình và kiểm tra việc triển khai hỗn hợp phiên bản.

**"Mã nhiều vòng lặp là tối ưu hơn."** Không có bảo đảm như vậy. Compiler/runtime có thể tối ưu các cách viết khác nhau; một số abstraction giúp JIT, một số làm tăng cấp phát. Phải đo theo hệ thống thực.

**"Refactoring chỉ đổi cấu trúc nên không ảnh hưởng hiệu năng."** Refactoring nhằm giữ hành vi chức năng quan sát được, nhưng có thể thay đổi đặc tính phi chức năng như thời gian, bộ nhớ và mẫu cấp phát. Với hot path, các thuộc tính này là điều kiện chấp nhận.

**"Chỉ cần test unit là đủ."** Unit test cần thiết nhưng không chứng minh API cũ còn dùng được, generator còn tái lập được hoặc p99 vẫn đạt SLO. Loại test phải tương ứng với ràng buộc.

## 10. Tự kiểm tra tư duy chẩn đoán

**Câu 1.** Công cụ báo Duplicate Code trên 80 file sinh từ Protobuf. Một kỹ sư đề xuất Extract Method thủ công ở cả 80 file. Cần hỏi gì trước?

*Gợi ý trả lời:* xác nhận đây là output sinh lại được, nguồn schema/template và cơ chế generator. Nếu cần cải thiện, thử thay đổi ở nguồn sinh hoặc cấu hình; kiểm tra tác động lên protocol và khả năng tái sinh. Số file trùng lặp đơn lẻ không đủ chứng minh cần refactor.

**Câu 2.** Một hàm cũ ít người gọi bị đánh dấu Large Class/Dead Code trong báo cáo. Xóa hàm làm một ứng dụng khách cũ đang chạy lỗi. Đã bỏ sót loại bằng chứng nào?

*Gợi ý trả lời:* hợp đồng tương thích và người dùng thực tế. Trước khi xóa phải xác minh consumer, phiên bản hỗ trợ và binary/source/API compatibility tùy nền tảng. Có thể giữ facade, đánh dấu deprecated và lập lộ trình di chuyển.

**Câu 3.** Sau khi thay vòng lặp bằng chuỗi filter/map/reduce, code dễ đọc hơn nhưng p99 tăng vượt SLO. Có nên merge vì unit test đều xanh?

*Gợi ý trả lời:* chưa nên. Unit test chứng minh một phần hành vi, còn SLO là ràng buộc được đặt ra. Cần đo lặp lại trong điều kiện tương đương, xem profiler và bộ nhớ, tìm cách tách trách nhiệm mà vẫn đạt hiệu năng hoặc hoàn tác thay đổi.

**Câu 4.** Hai phương thức chuyển định dạng có nội dung tương tự; một phương thức phục vụ hóa đơn mới, phương thức còn lại phục vụ bản ghi lịch sử phải giữ cách làm tròn cũ. Có nên gom thành một hàm?

*Gợi ý trả lời:* không mặc nhiên. Hai phương thức có semantics khác nhau; có thể chia sẻ phần bất biến được chứng minh, nhưng phải giữ rõ quy tắc làm tròn theo phiên bản và test dữ liệu lịch sử.

## 11. Checklist dùng khi review hoặc refactoring

- [ ] Đã mô tả code smell bằng ví dụ thay đổi/rủi ro cụ thể thay vì chỉ dẫn lại cảnh báo công cụ.
- [ ] Đã xác định file là mã tự viết, mã sinh ở mỗi build hay mã sinh một lần và hiện được quản lý thủ công.
- [ ] Nếu là mã sinh, đã tìm nguồn chân lý và kiểm tra khả năng tái sinh, diff, contract/protocol.
- [ ] Nếu là mã tương thích, đã xác định consumer, hợp đồng cũ, dữ liệu cũ và kế hoạch phiên bản.
- [ ] Nếu là hot path, đã xác định SLO, workload, profiler và baseline trước thay đổi.
- [ ] Đã chọn refactoring giải quyết nguyên nhân và giới hạn phạm vi thay đổi.
- [ ] Đã có test hành vi, test tích hợp/contract và test hiệu năng phù hợp ràng buộc.
- [ ] Đã ghi lại lợi ích, giới hạn, kết quả đo và lý do giữ những cấu trúc có vẻ là smell.

### Ghi nhớ

**Mã sinh cần chẩn đoán theo nguồn chân lý; mã tương thích cần chẩn đoán theo hợp đồng; mã nhạy cảm hiệu năng cần chẩn đoán theo đo đạc.** Với mọi bối cảnh, code smell là điểm bắt đầu đặt câu hỏi. Quyết định refactor chỉ vững khi dựa trên tác động thực, kiểm thử phù hợp và hiểu đúng những ràng buộc mà cấu trúc mã đang phục vụ.
