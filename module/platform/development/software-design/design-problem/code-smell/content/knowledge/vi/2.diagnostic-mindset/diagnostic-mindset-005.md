# Phân biệt độ phức tạp của bài toán với độ phức tạp do cách tổ chức mã

> **Chương:** Tư duy chẩn đoán  
> **Phạm vi:** Trong thiết kế phần mềm, phân biệt những quy tắc và ràng buộc thật sự phải xử lý với những khó khăn phát sinh từ cấu trúc mã. Từ đó đọc code smell đúng ngữ cảnh, kiểm chứng bằng test và chỉ số, rồi chọn refactoring có mục đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả **độ phức tạp vốn có của bài toán** và **độ phức tạp phát sinh từ cách hiện thực** mà không đánh đồng chúng với số dòng mã.
2. Nhận ra những yếu tố nghiệp vụ khó loại bỏ như quy tắc chồng lấn, trạng thái, ngoại lệ, bất biến, tính nhất quán và ràng buộc hiệu năng.
3. Nhận ra phần phức tạp do tổ chức mã như trách nhiệm đan xen, sao chép chính sách, phụ thuộc vòng, trừu tượng thiếu giá trị và đường đi sửa đổi quá dài.
4. Dùng lịch sử thay đổi, kịch bản nghiệp vụ, phép thử và chỉ số để phân biệt hai loại phức tạp trước khi áp dụng refactoring.
5. Đề xuất thay đổi thiết kế giúp **người bảo trì đối mặt với ít thông tin không liên quan hơn** mà vẫn giữ nguyên các quyết định nghiệp vụ cần thiết.

## 1. Vì sao phân biệt hai loại phức tạp?

Một đoạn mã khó đọc có thể khó vì **bản thân vấn đề nhiều điều kiện cần xử lý**, hoặc vì **cách tổ chức mã buộc người đọc phải làm thêm việc không cần thiết**. Hai nguồn khó khăn có thể xuất hiện cùng lúc.

Ví dụ:

- Một hệ thống hoàn tiền phải phân biệt đơn đã giao, đơn chưa giao, hoàn tiền một phần, coupon đã dùng, giao dịch thanh toán thất bại và yêu cầu hoàn tiền lặp lại. Các trường hợp này là **yêu cầu phải xử lý** nếu chúng thật sự tồn tại trong nghiệp vụ.
- Nếu cùng quy tắc hoàn tiền được sao chép ở controller, tác vụ chạy nền và công cụ chăm sóc khách hàng, mỗi lần đổi chính sách cần sửa cả ba nơi. Đó là **chi phí do cấu trúc phần mềm**.
- Nếu đưa toàn bộ quy tắc vào một phương thức khổng lồ, người đọc phải vừa giữ nhiều trạng thái trong đầu vừa phân biệt log, thao tác cơ sở dữ liệu và quyết định nghiệp vụ. Cấu trúc mã làm tăng gánh nặng nhận thức lên bài toán vốn đã phức tạp.

Vì vậy, kết luận “hàm có nhiều nhánh, cần tách ngay” là thiếu cơ sở. Cần hỏi: **Những nhánh này đại diện cho yêu cầu nào, và việc chúng nằm cạnh nhau hay bị phân tán có khiến thay đổi khó hơn không?**

## 2. Hai nguồn độ phức tạp: vốn có và phát sinh

Trong ngữ cảnh thiết kế, có thể dùng cặp khái niệm sau:

| Khía cạnh | Độ phức tạp **vốn có của bài toán** (essential/inherent) | Độ phức tạp **phát sinh từ cách hiện thực** (accidental/incidental) |
| --- | --- | --- |
| Nguồn gốc | Quy tắc nghiệp vụ, trạng thái hợp lệ, ngoại lệ, yêu cầu kỹ thuật và ràng buộc phải đáp ứng. | Cách tổ chức trách nhiệm, biểu diễn dữ liệu, phụ thuộc, cấu trúc điều khiển, công nghệ và thói quen lập trình. |
| Câu hỏi | “Hệ thống phải phân biệt/đảm bảo điều gì để đúng yêu cầu?” | “Lập trình viên đang phải hiểu/sửa thêm điều gì do cách viết mã?” |
| Ví dụ | Mỗi yêu cầu thanh toán phải tránh thu tiền hai lần; có quy tắc làm tròn; tồn kho không được âm. | Ba nơi tự tính tổng tiền; lớp miền phụ thuộc giao diện web; thay một chính sách phải sửa nhiều module không liên quan. |
| Cách giải quyết | Mô hình hóa rõ trạng thái, bất biến và chính sách; làm rõ đặc tả; dùng thuật toán phù hợp. | Đổi ranh giới trách nhiệm, giảm sao chép, đặt tên rõ, chỉnh hướng phụ thuộc, giảm các lớp gián tiếp không mang giá trị. |
| Đích đến | Các quy tắc cần thiết vẫn được mô tả và kiểm chứng đầy đủ. | Việc hiểu, kiểm thử và sửa các quy tắc ấy ít tốn công hơn. |

**Đây là phân loại theo bối cảnh, không phải nhãn vĩnh viễn cho một dòng mã.** Một yêu cầu trước đây bắt buộc có thể được bỏ sau khi nghiệp vụ đổi; một ràng buộc hạ tầng có thể mất đi khi đổi kiến trúc. Ngược lại, lựa chọn kỹ thuật như xử lý bất đồng bộ có thể trở nên bắt buộc do tải và độ trễ thực tế.

Nhiệm vụ của người thiết kế không phải “xóa mọi độ phức tạp” mà là:

1. **Giữ và làm rõ** những khác biệt có ý nghĩa đối với hành vi.
2. **Loại hoặc cô lập** những khó khăn không phục vụ yêu cầu.
3. **Không che khuất** quyết định quan trọng bằng trừu tượng quá mức.

### 2.1. Độ phức tạp vốn có có thể đến từ đâu?

- **Quy tắc kết hợp:** Đơn hàng vừa có mã giảm giá, hạng thành viên và ưu đãi vận chuyển; thứ tự áp dụng ảnh hưởng kết quả.
- **Nhiều trạng thái:** Thanh toán có thể ở trạng thái tạo, chờ xác nhận, hoàn tất, thất bại, hoàn một phần. Không phải mọi chuyển trạng thái đều hợp lệ.
- **Ngoại lệ và quy định:** Điều kiện hợp đồng, thuế, quyền riêng tư, hạn mức và thời hạn có thể tạo các nhánh xử lý không được tự ý loại bỏ.
- **Tính đồng thời và phân tán:** Hai yêu cầu cùng giữ một mặt hàng, thông điệp được giao nhiều lần, sự cố mạng xảy ra giữa các bước. Hệ thống cần chiến lược nhất quán, retry và idempotency.
- **Dữ liệu và môi trường:** Dữ liệu cũ có nhiều phiên bản, múi giờ, loại tiền, định dạng import hoặc ràng buộc tương thích ngược.
- **Giới hạn thuật toán:** Có bài toán cần duyệt lượng dữ liệu lớn, tìm phương án tối ưu hoặc xử lý tính toán phức tạp. Chi phí tính toán có thể là đặc tính của bài toán và ràng buộc được chọn.

Những yếu tố này phải có một nơi trong thiết kế để được diễn đạt, dù mã nguồn được chia thành bao nhiêu phương thức.

### 2.2. Độ phức tạp do cách tổ chức mã thường đến từ đâu?

- **Nhiều trách nhiệm trong cùng một khối:** Lớp vừa quyết định chính sách, gọi HTTP, lưu database và định dạng email.
- **Quy tắc phân tán:** Controller, batch job và màn hình báo cáo có các bản triển khai tương tự của cùng một quyết định.
- **Phụ thuộc không phù hợp:** Logic miền phụ thuộc framework web hoặc gọi ngược từ tầng thấp lên tầng cao.
- **Điều kiện lặp và biểu thức mơ hồ:** Một điều kiện nghiệp vụ xuất hiện ở nhiều nhánh với tên biến không nói rõ ý nghĩa.
- **Gián tiếp quá mức:** Để hiểu một phép tính đơn giản phải đi qua nhiều interface, facade và adapter không mang thêm ý nghĩa.
- **Dữ liệu rời rạc:** Cùng bộ tham số được truyền xuyên nhiều tầng, dễ đảo vị trí và khó giữ bất biến.
- **Trạng thái ẩn:** Hàm đọc/ghi biến toàn cục hoặc tác dụng phụ không thể suy ra từ hợp đồng của hàm.

Một phần cấu trúc kỹ thuật là cần thiết: repository, transaction hay message broker không tự động là “phức tạp phát sinh có hại”. Chỉ khi cách tổ chức tạo **chi phí không tương xứng với chức năng và ràng buộc** mới có lý do refactor.

## 3. Đừng nhầm độ phức tạp thiết kế với các chỉ số đo mã

Từ “complexity” được dùng ở nhiều cấp độ khác nhau:

| Thuật ngữ | Thực sự nói về điều gì? | Không tự chứng minh điều gì? |
| --- | --- | --- |
| **Độ phức tạp nghiệp vụ** | Số lượng và mối quan hệ giữa quy tắc, trạng thái, bất biến, tác nhân. | Không trực tiếp chỉ ra nên có bao nhiêu class. |
| **Độ phức tạp thuật toán** | Chi phí thời gian/bộ nhớ tăng theo kích thước đầu vào, ví dụ O(n), O(n log n). | Hàm dùng thuật toán O(n²) không nhất thiết khó đọc; hàm O(n) không nhất thiết dễ bảo trì. |
| **Cyclomatic complexity** | Số đường đi độc lập theo cấu trúc điều khiển, liên quan đến nhánh quyết định. | Không biết vì sao có nhánh, chúng có cần thiết hay không. |
| **Cognitive complexity** | Ước lượng độ khó theo dõi luồng điều khiển/lồng nhau theo quy tắc của công cụ. | Không đo đầy đủ việc phải nhảy qua nhiều file, thiếu ngữ cảnh miền hoặc phụ thuộc ẩn. |
| **Coupling/cohesion** | Mức liên kết phụ thuộc và mức gắn kết về trách nhiệm/trạng thái. | Coupling cao không luôn sai ở tầng điều phối; cohesion cao không bảo đảm chính sách đúng. |
| **LOC, số method, số class** | Kích thước bề mặt mã. | Lớp nhỏ không mặc nhiên đơn trách nhiệm; nhiều class hơn không mặc nhiên dễ hiểu. |

Một thuật toán đúng phải phân biệt nhiều trường hợp có thể vẫn có cyclomatic complexity cao. Ngược lại, có thể có rất ít nhánh nhưng phải đọc mười file, và một thay đổi nhỏ phải sửa tám nơi. Trong trường hợp sau, **độ phức tạp bảo trì** lớn dù số nhánh thấp.

Ví dụ, dưới đây là quy tắc chuyển trạng thái minh họa, mỗi chuyển trạng thái được đặt tên có chủ đích:

~~~typescript
type PaymentStatus =
  | "CREATED"
  | "AUTHORIZED"
  | "CAPTURED"
  | "REFUNDED"
  | "FAILED";

const allowedTransitions: Record<PaymentStatus, PaymentStatus[]> = {
  CREATED: ["AUTHORIZED", "FAILED"],
  AUTHORIZED: ["CAPTURED", "FAILED"],
  CAPTURED: ["REFUNDED"],
  REFUNDED: [],
  FAILED: []
};

function canTransition(from: PaymentStatus, to: PaymentStatus): boolean {
  return allowedTransitions[from].includes(to);
}
~~~

Bảng trạng thái có nhiều trường hợp vì yêu cầu nghiệp vụ; biểu diễn bằng bảng giúp **làm lộ quy tắc**, không “loại bỏ” số trường hợp cần xem xét. Bảng trên chỉ là mô hình giả định tối giản: hệ thống thực có thể cần hoàn tiền một phần, nhiều lần capture và cơ chế xử lý giao dịch đồng thời.

## 4. Ví dụ xuyên suốt: phí vận chuyển có quy tắc thật, mã bị tổ chức chưa tốt

Giả sử sản phẩm bán hàng có chính sách **minh họa** (không phải khuyến nghị nghiệp vụ):

1. Giao trong Việt Nam có phí cơ bản 30.000 đồng.
2. Nếu đơn giao trong Việt Nam đạt 500.000 đồng, **phí cơ bản** được miễn.
3. Giao ra nước ngoài có phí cơ bản 120.000 đồng.
4. Giao đến khu vực xa cộng phụ phí 20.000 đồng.
5. Hàng dễ vỡ cộng phụ phí 15.000 đồng.
6. Miễn phí cơ bản **không miễn hai loại phụ phí**; các phí được tính trên số nguyên đồng, không làm tròn thêm.

Các quy tắc này có những nhánh cần thiết. Nếu sau này thêm quy tắc “khu vực xa ở nước ngoài không có phụ phí”, hệ thống phải biểu diễn thêm ngoại lệ. Ta không thể loại bỏ ngoại lệ hợp lệ chỉ để giảm chỉ số complexity.

### 4.1. Mã ban đầu: dấu hiệu của sự phức tạp do tổ chức

Đoạn TypeScript dưới đây mô phỏng hai nơi tự tính cùng chính sách. Mã được rút gọn để quan sát thiết kế, bỏ qua khai báo những interface phụ trợ không liên quan:

~~~typescript
class CheckoutService {
  calculateAmount(order: Order): number {
    let shipping = order.country === "VN" ? 30_000 : 120_000;
    if (order.country === "VN" && order.subtotal >= 500_000) {
      shipping = 0;
    }
    if (order.remoteArea) shipping += 20_000;
    if (order.fragile) shipping += 15_000;
    return order.subtotal + shipping;
  }
}

class InvoiceBuilder {
  shippingLine(order: Order): number {
    let shipping = order.country === "VN" ? 30_000 : 120_000;
    if (order.country === "VN" && order.subtotal >= 500_000) {
      shipping = 0;
    }
    if (order.remoteArea) shipping += 20_000;
    if (order.fragile) shipping += 15_000;
    return shipping;
  }
}
~~~

**Phần phức tạp vốn có:** phân biệt trong/ngoài nước, ngưỡng miễn phí và hai loại phụ phí. Các câu hỏi như “miễn phí có bao gồm phụ phí?” là câu hỏi nghiệp vụ, không tự được giải quyết bằng cách chia method.

**Phần phức tạp do tổ chức:** cùng chính sách nằm trong hai lớp. Nếu ngưỡng đổi, phải cập nhật ít nhất hai nơi; quên một nơi sẽ khiến checkout và hóa đơn khác kết quả. Một bên vừa tính số tiền cuối cùng, một bên hiển thị phí, nhưng không vì thế mỗi bên phải tự **quyết định phí**.

Ở đây, **Duplicate Code** là triệu chứng trực tiếp; nếu mỗi thay đổi chính sách đòi sửa nhiều thành phần, có thêm dấu hiệu **Shotgun Surgery**. Cần xác minh hai nơi thật sự dùng cùng hợp đồng phí trước khi hợp nhất, vì phí ước tính và phí chốt thực tế có thể là hai sản phẩm nghiệp vụ khác nhau.

### 4.2. Refactoring theo nguyên nhân: một nơi sở hữu chính sách

Nếu chủ sản phẩm xác nhận checkout và hóa đơn phải dùng cùng kết quả phí đã chốt, ta có thể diễn đạt chính sách thành một hàm thuần và để hai nơi nhận kết quả:

~~~typescript
type ShippingInput = {
  country: string;
  subtotalVnd: number;
  remoteArea: boolean;
  fragile: boolean;
};

type ShippingQuote = {
  baseFeeVnd: number;
  remoteSurchargeVnd: number;
  fragileSurchargeVnd: number;
  totalVnd: number;
};

function quoteShipping(input: ShippingInput): ShippingQuote {
  const domestic = input.country === "VN";
  const baseFeeVnd = domestic && input.subtotalVnd >= 500_000
    ? 0
    : domestic ? 30_000 : 120_000;

  const remoteSurchargeVnd = input.remoteArea ? 20_000 : 0;
  const fragileSurchargeVnd = input.fragile ? 15_000 : 0;

  return {
    baseFeeVnd,
    remoteSurchargeVnd,
    fragileSurchargeVnd,
    totalVnd: baseFeeVnd + remoteSurchargeVnd + fragileSurchargeVnd
  };
}

class CheckoutService {
  calculateAmount(order: Order): number {
    return order.subtotal + quoteShipping({
      country: order.country,
      subtotalVnd: order.subtotal,
      remoteArea: order.remoteArea,
      fragile: order.fragile
    }).totalVnd;
  }
}

class InvoiceBuilder {
  shippingLine(order: Order): number {
    return quoteShipping({
      country: order.country,
      subtotalVnd: order.subtotal,
      remoteArea: order.remoteArea,
      fragile: order.fragile
    }).totalVnd;
  }
}
~~~

Trong ví dụ nhỏ này, hai nơi vẫn phải chuẩn bị cùng đầu vào; nếu dự án thường xuyên có nhiều thành phần tiêu thụ, có thể cân nhắc một **ShippingInput mapper** chung hoặc truyền **ShippingQuote** được tính một lần tại điểm lập đơn. Quyết định đó phụ thuộc dữ liệu chốt ở thời điểm nào. Không nên thêm service, interface hay cơ chế cache khi chưa có lý do thực tế.

**Độ phức tạp nghiệp vụ vẫn tồn tại:** Hàm **quoteShipping** còn phân nhánh, và bốn quy tắc phí phải có test. Sự cải thiện là **quy tắc tập trung ở một nơi có tên rõ**, mỗi lần đổi chính sách có phạm vi sửa nhỏ hơn. Bốn điều kiện đã được diễn đạt dễ kiểm tra, chứ không bị xóa đi.

### 4.3. Kiểm tra kết quả với ca cụ thể

| Đơn hàng minh họa | Phí cơ bản | Phụ phí xa | Phụ phí dễ vỡ | Tổng phí |
| --- | ---: | ---: | ---: | ---: |
| VN, đơn 400.000 đồng, không phụ phí | 30.000 | 0 | 0 | **30.000** |
| VN, đơn 500.000 đồng, không phụ phí | 0 | 0 | 0 | **0** |
| VN, đơn 500.000 đồng, ở xa, dễ vỡ | 0 | 20.000 | 15.000 | **35.000** |
| Ngoài VN, đơn 700.000 đồng, ở xa | 120.000 | 20.000 | 0 | **140.000** |
| Ngoài VN, đơn 700.000 đồng, dễ vỡ | 120.000 | 0 | 15.000 | **135.000** |

Các kết quả cần giống nhau **trước và sau refactor** với cùng đầu vào và điều kiện nghiệp vụ. Nếu thay đổi cách hiểu “miễn phí vận chuyển” để miễn cả phụ phí, đó là **thay đổi chính sách**, phải tách khỏi refactor.

~~~typescript
// Ví dụ Jest/Vitest, khi đã import hàm quoteShipping.
describe("shipping policy", () => {
  it("does not waive surcharges when base fee is free", () => {
    expect(quoteShipping({
      country: "VN",
      subtotalVnd: 500_000,
      remoteArea: true,
      fragile: true
    }).totalVnd).toBe(35_000);
  });

  it("charges international base fee and remote surcharge", () => {
    expect(quoteShipping({
      country: "US",
      subtotalVnd: 700_000,
      remoteArea: true,
      fragile: false
    }).totalVnd).toBe(140_000);
  });
});
~~~

Trong sản phẩm thật, vẫn phải bổ sung kiểm tra giá trị đầu vào (ví dụ subtotal không âm), cách xác định khu vực xa, chính sách tiền tệ và thời điểm chốt phí. Những ràng buộc đó là một phần của đặc tả cần xác minh, không nên đoán để rồi xem sai lệch hành vi là “refactoring”.

## 5. Phương pháp chẩn đoán: mỗi câu hỏi loại bỏ một kiểu nhầm lẫn

Một quy trình hiệu quả bắt đầu từ **yêu cầu thay đổi cụ thể**, rồi lần ngược đến nguồn phức tạp:

~~~mermaid
flowchart TD
    A["Chọn tình huống khó sửa hoặc khó test"] --> B["Liệt kê quy tắc, trạng thái và ràng buộc phải giữ"]
    B --> C["Vẽ nơi quyết định, luồng dữ liệu, nơi I/O xảy ra"]
    C --> D["Tìm nguyên nhân gây khó: chính sách hay cách tổ chức?"]
    D --> E{"Có bỏ bước hay gộp trách nhiệm mà vẫn giữ yêu cầu?"}
    E -- "Không" --> F["Làm rõ mô hình, tên gọi, bảng trạng thái và test"]
    E -- "Có" --> G["Đưa trách nhiệm về đúng nơi, giảm lặp và phụ thuộc"]
    F --> H["Kiểm tra hành vi và kịch bản thay đổi"]
    G --> H
    H --> I["Đọc kết quả, điều chỉnh giả thuyết"]
~~~

### Bước 1 — Ghi hiện tượng bằng quan sát, không gán nhãn nguyên nhân

Nên ghi: “Để thêm một loại coupon, developer phải sửa **CheckoutController**, **ReceiptRenderer** và **ExportJob**; một PR trước từng bỏ sót export”.

Không nên viết ngay: “Hệ thống vi phạm SRP vì code tệ”. Kết luận về phân chia trách nhiệm phải dựa trên đường đi của yêu cầu, không suy từ cảm giác.

### Bước 2 — Lập danh mục những khác biệt bắt buộc của bài toán

Đặt câu hỏi: những trường hợp nào **thực sự tạo kết quả khác nhau**? Với hệ thống hoàn tiền:

- Khách hủy trước khi giao hay trả hàng sau khi giao?
- Đã thu tiền hay chỉ giữ tiền?
- Có hoàn một phần không? Có cho hoàn hai lần vào cùng giao dịch không?
- Nếu gateway trả lời chậm hoặc retry, điều gì bảo đảm không ghi hai lần?

Nếu các khác biệt đều được nghiệp vụ xác nhận, chúng cần nơi biểu diễn rõ. Một vài điều kiện có thể được gộp thành bảng chính sách hoặc state machine, nhưng **không được bỏ trường hợp hợp lệ** chỉ để giảm số nhánh.

### Bước 3 — Lập bản đồ đường đi của một yêu cầu

Với yêu cầu cụ thể, lần theo đầu vào, nơi ra quyết định, nơi lưu trạng thái và nơi phát tác dụng phụ. Đánh dấu ba loại thao tác:

1. **Quyết định:** Xác định giá, quyền truy cập, điều kiện hoàn tiền, trạng thái tiếp theo.
2. **Điều phối:** Gọi chính sách, repository, gateway, gửi sự kiện đúng thứ tự.
3. **Biến đổi/biểu diễn:** Chuyển DTO, render thông báo, serialize JSON, format số tiền.

Việc có nhiều bước điều phối **có thể là cần thiết**. Rủi ro nằm ở chỗ mỗi bước lại tự quyết định cùng một chính sách hoặc tầng UI phải biết chi tiết nghiệp vụ không thuộc trách nhiệm của nó.

### Bước 4 — Đặt hai giả thuyết cạnh tranh

Ví dụ, một phương thức có 15 nhánh:

- **Giả thuyết A:** Phương thức là bảng quyết định nghiệp vụ nhiều điều kiện, nhánh cần thiết và nằm đúng một nơi.
- **Giả thuyết B:** Phương thức trộn quy tắc chiết khấu, lỗi mạng và logic hiển thị, nên nhiều nhánh không liên quan bị nhốt cùng một khối.

Kiểm tra bằng cách gắn nhãn từng nhánh theo mục đích. Nếu nhóm nhánh thay đổi độc lập và cần test độc lập, có cơ sở phân tách trách nhiệm. Nếu các nhánh đều là chuyển trạng thái cùng một máy trạng thái, có thể biểu diễn thành bảng, enum hoặc đối tượng policy để dễ hiểu nhưng không nhất thiết phải tạo nhiều lớp.

### Bước 5 — Tìm bằng chứng phản bác, không chỉ bằng chứng thuận

Nguồn bằng chứng hữu ích:

| Nguồn | Giúp trả lời | Cách tránh hiểu sai |
| --- | --- | --- |
| **Yêu cầu và ví dụ nghiệp vụ** | Điều kiện, bất biến và ngoại lệ có thật hay không? | Một yêu cầu thiếu chi tiết không chứng minh điều kiện mã hiện tại là thừa. |
| **Test và dữ liệu thực tế** | Hệ thống phải cho kết quả gì ở biên, khi lỗi và khi retry? | Coverage cao không bảo đảm các khẳng định đúng; test có thể đang kiểm tra hành vi sai. |
| **Lịch sử commit/PR** | Các file có thường cùng đổi vì một quy tắc không? | Co-change do format hoặc đổi tên không chứng minh trách nhiệm bị phân tán. |
| **Call graph / luồng dữ liệu** | Ai quyết định, ai điều phối và ai chỉ tiêu thụ kết quả? | Dependency tĩnh có thể bỏ sót dynamic dispatch hoặc dependency injection. |
| **Chỉ số tĩnh** | Nơi nào nhiều nhánh, có phụ thuộc dày, nhiều sao chép, churn cao? | Chỉ số định hướng chỗ cần điều tra; không xác lập nguyên nhân. |
| **Người hiểu miền nghiệp vụ** | Hai quy tắc trông giống nhau có cùng ý nghĩa và chu kỳ thay đổi không? | Cần đối chiếu ý kiến với hợp đồng, đặc tả và hành vi đang chạy. |

### Bước 6 — Dùng phép thử “nếu chỉ đổi một quy tắc”

Hãy giả sử ngày mai ngưỡng miễn phí vận chuyển từ 500.000 thành 600.000 đồng, nhưng mọi chức năng khác giữ nguyên:

- **Nếu phải sửa một nơi tính phí và test chính sách tương ứng:** phức tạp đang khá cục bộ.
- **Nếu phải sửa nhiều bản sao phép so sánh:** có khả năng phát sinh phức tạp do tổ chức.
- **Nếu phải cập nhật tài liệu, nhiều test và nội dung hiển thị phản ánh ngưỡng mới:** việc nhiều file đổi có thể hoàn toàn hợp lý, vì mỗi file mang một trách nhiệm khác.

Đếm số file chỉ là bước đầu; cần biết **vì sao** mỗi file đổi.

### Bước 7 — Quyết định với rủi ro và chi phí thực tế

Code smell có nhiều hơn một cách xử lý. Vùng mã bị đổi thường xuyên, có lỗi lặp và test khó nên được ưu tiên trước. Một parser dài nhưng ổn định, có test tốt và dễ lần theo có thể chưa cần tách. Đánh giá cả độ khó hiện tại, chi phí refactor và nguy cơ thay đổi hành vi.

## 6. Đọc năm code smell dưới lăng kính độ phức tạp

| Code smell | Khi độ phức tạp chủ yếu do bài toán | Khi độ phức tạp chủ yếu do tổ chức mã | Kiểm chứng và hướng xử lý có điều kiện |
| --- | --- | --- | --- |
| **Long Method** | Bộ phân tích cú pháp xử lý nhiều trạng thái và lỗi đầu vào có thật. | Một hàm trộn kiểm tra dữ liệu, tính phí, ghi DB, gửi email. | Gắn nhãn nhóm bước và lý do thay đổi. Dùng **Extract Method** cho bước có ý nghĩa; cân nhắc **Extract Class** hoặc **Move Method** nếu trách nhiệm sai chỗ. |
| **Large Class** | Một aggregate có bất biến và vòng đời phức tạp, các thao tác gắn chặt với cùng trạng thái. | Lớp chứa nhiều nhóm phương thức ít chung trạng thái, thay đổi bởi các nhóm nghiệp vụ khác nhau. | Xem cohesion, lý do thay đổi và quyền sở hữu dữ liệu trước khi tách. |
| **Duplicate Code** | Hai chính sách có phép tính giống nhưng quy định và chu kỳ thay đổi khác nhau. | Cùng một quy tắc được sao chép ở nhiều nơi và thường phải sửa đồng loạt. | Xác minh **cùng ngữ nghĩa** và hợp đồng; trích xuất chính sách chung nếu phù hợp, tránh gộp chỉ vì giống cú pháp. |
| **Feature Envy** | Một use case phải phối hợp nhiều đối tượng vì nó thực sự điều phối giao dịch. | Một controller truy cập sâu dữ liệu của entity khác để tự quyết định quy tắc của entity đó. | Phân biệt **đọc dữ liệu để điều phối** và **sở hữu chính sách**; cân nhắc **Move Method** hoặc policy/service phù hợp. |
| **Shotgun Surgery** | Thêm một trường hiển thị hợp lệ phải cập nhật nhiều đầu ra độc lập. | Đổi một quyết định nghiệp vụ đòi sửa nhiều module tự tính cùng quy tắc. | Phân loại từng file theo lý do sửa; xác lập nguồn quyết định duy nhất nếu chính sách bị phân tán. |

### Nhầm lẫn thường gặp: “cứ tách nhỏ là giảm phức tạp”

Hãy tưởng tượng quy tắc tính phí trong ví dụ được chuyển qua:

~~~text
CheckoutController
  -> ShippingFacade
    -> ShippingFactory
      -> FeeStrategyResolver
        -> FeeStrategy
          -> BaseFeeCalculator
          -> RemoteFeeCalculator
          -> FragileFeeCalculator
~~~

Nếu các lớp tồn tại chỉ để gọi tiếp một dòng mà không giải quyết khác biệt nghiệp vụ, người đọc phải chuyển qua nhiều file chỉ để biết một phép cộng. Độ dài mỗi phương thức giảm, nhưng **chi phí truy vết tăng**. Mô hình nhiều chiến lược là hợp lý khi thật sự có nhiều nhà vận chuyển, chính sách độc lập được cấu hình hoặc nhu cầu thay thế trong runtime. Nếu không, một hàm chính sách rõ ràng dễ bảo trì hơn.

Ngược lại, gom tất cả vào một file cũng không tự tối ưu: có thể khiến một thay đổi về tồn kho làm hỏng tính giá. **Ranh giới tốt dựa vào tính liên quan và lý do thay đổi**, không phải một ngưỡng kích thước.

## 7. Phức tạp do hệ thống phân tán: ví dụ tránh một chẩn đoán sai

Một hệ thống đặt hàng nhận thanh toán qua gateway bên ngoài. Người dùng có thể nhấn “Thanh toán” hai lần; gateway có thể trả lời trễ hoặc gửi webhook lặp. Bài toán yêu cầu:

- Một giao dịch không bị ghi nhận thu tiền hai lần.
- Trạng thái đơn chỉ chuyển theo quan hệ hợp lệ.
- Hệ thống vẫn phục hồi được sau lỗi mạng hoặc tiến trình chết giữa các bước.
- Những lần retry trả về kết quả nhất quán theo định danh yêu cầu.

Đó là **độ phức tạp của ràng buộc hệ thống**, không thể xóa bằng một lệnh **Extract Method**. Ta có thể cần transaction, idempotency key, kiểm soát chuyển trạng thái, outbox hoặc cơ chế retry tùy hệ thống cụ thể.

Tuy nhiên, nếu mỗi webhook handler, API handler và job lại có một cách kiểm tra idempotency riêng, **cùng ràng buộc vốn có** đang bị hiện thực bằng **phức tạp tổ chức không cần thiết**. Một thành phần chịu trách nhiệm nhận diện yêu cầu lặp và cập nhật trạng thái nhất quán có thể giảm rủi ro, miễn là cơ chế chịu lỗi vẫn đúng trong điều kiện đồng thời.

Điểm mấu chốt: **đưa điều kiện sang service khác không giải quyết race condition**. Phải xác minh tính nguyên tử, cạnh tranh ghi và những đường thực thi thực tế bằng test tích hợp hoặc thử nghiệm đồng thời phù hợp.

## 8. Đo lường có mục đích: dùng chỉ số để tìm bằng chứng

Chỉ số hữu ích khi đặt cạnh một kịch bản bảo trì cụ thể. Có thể ghi bảng trước/sau như sau:

| Khía cạnh đánh giá | Trước refactor | Kết quả mong muốn sau refactor |
| --- | --- | --- |
| **Nơi sở hữu chính sách** | Hai lớp tự tính phí giao hàng. | Một hợp đồng **quoteShipping** thống nhất; bên ngoài chỉ tiêu thụ kết quả. |
| **Thay đổi ngưỡng phí** | Cần cập nhật hai biểu thức và hai bộ test tương tự. | Sửa một quy tắc; các bên dùng chung được kiểm tra bằng test tích hợp khi cần. |
| **Kiểm tra ca biên** | Test phí gắn chặt với controller hoặc builder. | Có test thuần cho ngưỡng, quốc gia, phụ phí; kiểm tra thêm đầu ra ở ranh giới tích hợp. |
| **Phụ thuộc và luồng dữ liệu** | Chính sách nằm trong các lớp điều phối và trình bày. | Phụ thuộc hướng vào chính sách miền rõ ràng; không tăng vòng phụ thuộc. |
| **Kết quả nghiệp vụ** | Tính phí theo bộ quy tắc đã chốt. | **Giữ nguyên** kết quả với cùng đầu vào và trạng thái. |

Trong dự án thật, có thể theo dõi thêm:

- **Change frequency/churn:** module nào thường xuyên đổi và vì sao; ưu tiên vùng vừa đổi nhiều vừa có sai sót.
- **Co-change:** những file nào thường đổi cùng nhau do **cùng một quyết định**, sau khi loại commit đổi tên hoặc định dạng.
- **Cyclomatic/cognitive complexity:** xem khả năng test nhánh, độ lồng và khó theo luồng điều khiển.
- **Fan-in/fan-out/coupling:** theo dõi hướng phụ thuộc và mức lan truyền khi sửa một API.
- **Duplication:** đo trùng lặp kết hợp với hiểu biết về **ngữ nghĩa**, vì hai đoạn giống chữ có thể thuộc hai chính sách khác nhau.
- **Chi phí thực tế của một thay đổi đại diện:** số điểm phải đưa ra cùng quyết định, thời gian hiểu code, số nơi dễ bỏ sót, khả năng kiểm thử.

**Đừng áp một ngưỡng LOC/complexity như quy luật chung.** Chỉ số là công cụ tìm nơi cần xem xét và hỗ trợ kiểm chứng kết quả; quyết định thiết kế phụ thuộc đặc tả, phụ thuộc hiện hữu, tần suất thay đổi, mức rủi ro và khả năng test.

## 9. Chọn refactoring theo kết quả chẩn đoán

Các kỹ thuật sau giải quyết những loại ma sát khác nhau:

| Vấn đề đã có bằng chứng | Kỹ thuật có thể cân nhắc | Điều kiện thành công |
| --- | --- | --- |
| Một phép tính có các bước ổn định nhưng khó nhận diện ý nghĩa. | **Extract Method**, **Rename**, **Replace Magic Number with Named Constant**. | Người đọc hiểu được các bước và test hành vi vẫn xanh. |
| Phương thức điều phối đang chứa chính sách của một đối tượng miền. | **Move Method**, chuyển sang policy/domain service hoặc entity phù hợp. | Quyết định đặt gần nơi sở hữu quy tắc và dữ liệu; giảm phụ thuộc sai hướng. |
| Lớp gom nhiều nhóm hành vi thay đổi độc lập. | **Extract Class**, tách theo trách nhiệm; dùng composition. | Một yêu cầu tác động chủ yếu một thành phần; không tạo vòng phụ thuộc mới. |
| Một chính sách bị sao chép tại nhiều điểm dùng. | **Extract Function**, **Extract Class** hoặc dùng một đối tượng chính sách. | Một lần đổi chính sách có một nguồn quyết định; các bên nhận kết quả nhất quán. |
| Quy tắc hợp lệ nhiều trạng thái nhưng biểu diễn bằng điều kiện lồng khó đọc. | **State machine**, bảng quyết định, enum có ý nghĩa, guard clauses. | Các trạng thái/ngoại lệ được diễn đạt và kiểm thử đầy đủ, không làm mất quy tắc. |
| Các biến thể nghiệp vụ thay đổi độc lập và chọn theo ngữ cảnh. | **Strategy**, bảng cấu hình, đa hình tùy độ phức tạp. | Thêm biến thể không lan sang nhiều nhánh, nhưng vẫn dễ truy vết hành vi. |
| Phụ thuộc chéo làm test khó và sửa một nơi lan nhiều tầng. | Điều chỉnh ranh giới module, dependency inversion hoặc API rõ ràng. | Hướng phụ thuộc nhất quán; quy tắc có thể test trong phạm vi phù hợp. |

Refactoring **thay cấu trúc nhưng bảo toàn hành vi quan sát được**. Nếu loại một quy tắc để đơn giản hóa nghiệp vụ, đó là một **quyết định thay đổi yêu cầu**, cần được quản lý riêng. Không nên trộn sửa bug, thay chính sách và chuyển cấu trúc trong một bước lớn khó kiểm chứng.

### Trình tự triển khai an toàn

1. Chọn một thay đổi thực tế đang đau đớn, ghi rõ vì sao.
2. Viết/hoàn thiện test **characterization** cho hành vi hiện có nếu hệ thống chưa có đủ test; bổ sung test yêu cầu đã được xác nhận.
3. Phân loại các nhánh nào biểu diễn quy tắc, những đoạn nào chỉ là cách tổ chức mã.
4. Chọn bước refactor nhỏ nhất xử lý nguyên nhân được bằng chứng ủng hộ.
5. Chạy test ở mức phù hợp (unit, integration, hợp đồng, và thử nghiệm đồng thời khi có ràng buộc race).
6. Thử lại kịch bản thay đổi: nay sửa ít nơi vì cùng một lý do hơn chưa? Mã dễ hiểu và các bất biến còn được bảo vệ không?

Nếu một lần chia class giúp số dòng mỗi file giảm nhưng thêm tính năng vẫn phải sửa tất cả class, hãy xem lại ranh giới. Có thể phần mã vừa **di chuyển độ phức tạp** sang nhiều nơi mà không giảm chi phí.

## 10. Các bài tập chẩn đoán

### Bài 1 — Parser dài 250 dòng

Một parser có một phương thức 250 dòng, kiểm tra nhiều dạng token và báo nhiều loại lỗi. Nhóm bảo trì hiếm khi thay đổi định dạng, các test hợp lệ/không hợp lệ đều có và việc đọc luồng trạng thái khá rõ. Công cụ đánh dấu **Long Method**.

**Hỏi:** Nên lập tức tách thành hàng chục phương thức không? Cần quan sát gì?

**Gợi ý trả lời:** Chưa có đủ bằng chứng để tách. Nhiều nhánh có thể phản ánh độ phức tạp bắt buộc của ngữ pháp; tìm nơi có các trách nhiệm độc lập, phần lồng khó theo dõi hoặc test khó. Có thể cải thiện tên trạng thái và bảng chuyển trước; chỉ **Extract Method** ở bước có ý nghĩa riêng và sau khi đo được lợi ích.

### Bài 2 — Đổi phí giao hàng phải sửa sáu file

Yêu cầu thay ngưỡng miễn phí giao hàng khiến cần sửa API checkout, hóa đơn, email, màn hình quản trị, export và bản đặc tả. Một người kết luận: “Shotgun Surgery, phải gom tất cả vào một class”.

**Hỏi:** Kết luận đó đã đúng chưa?

**Gợi ý trả lời:** Chưa. Cần phân biệt file **tự tính phí** với file chỉ **hiển thị** kết quả hoặc chứa nội dung hướng dẫn. Nếu nhiều nơi đang tự quyết định cùng ngưỡng, tập trung chính sách có giá trị. Việc sửa nội dung hiển thị của nhiều kênh có thể là nhu cầu hợp lệ và không nên nhồi vào một class.

### Bài 3 — Hai đoạn code trùng nhau

Hàm tính tiền ước tính và hàm tính tiền đã chốt đều nhân số lượng với giá, cộng thuế, rồi làm tròn. Tuy nhiên, tiền ước tính dùng tỷ giá hiện tại, còn tiền đã chốt dùng tỷ giá khóa tại thời điểm thanh toán.

**Hỏi:** Có nên trích xuất cả hai vào một hàm chung chỉ vì giống cú pháp?

**Gợi ý trả lời:** Không nên vội. Hai hàm có **hợp đồng thời điểm** khác nhau. Có thể chia sẻ phép toán thuần khi ý nghĩa thật sự giống nhau, nhưng phải giữ riêng chính sách về tỷ giá và thời điểm chốt; test phải bao phủ chênh lệch hợp lệ.

### Bài 4 — Refactor xong vẫn khó sửa

Lớp **OrderManager** 800 dòng được tách thành năm service nhỏ. Chỉ số chiều dài lớp giảm, nhưng thay đổi chính sách hủy đơn vẫn sửa cả năm service và bổ sung rất nhiều mock.

**Hỏi:** Kết quả phản ánh điều gì?

**Gợi ý trả lời:** Độ phức tạp nhìn theo LOC giảm, nhưng có thể **độ phức tạp do cấu trúc tăng**. Cần xác định năm service có phân chia theo kỹ thuật (helper, validator, dispatcher...) trong khi một chính sách bị rải ra hay không. Thử một kịch bản hủy đơn, tìm nơi **quyết định** điều kiện hủy, rồi điều chỉnh trách nhiệm để chính sách có chủ sở hữu rõ.

### Bài 5 — Tính nhất quán thanh toán

Team muốn bỏ khóa đồng thời và idempotency key để đơn giản hóa code, vì test đơn luồng đã xanh.

**Hỏi:** Đây là refactor giảm độ phức tạp phát sinh hay làm mất độ phức tạp vốn có?

**Gợi ý trả lời:** Nếu retry và yêu cầu đồng thời có thật, bỏ bảo vệ có thể **vi phạm bất biến**, dù code ngắn hơn. Phải chứng minh cơ chế khác giữ tính nhất quán, hoặc thay đổi yêu cầu/hạ tầng có cơ sở. Test đơn luồng không chứng minh an toàn đồng thời.

## 11. Mẫu ghi chú cho một cuộc điều tra code smell

Có thể dùng khung sau trong code review hoặc refinement:

| Trường | Câu cần điền |
| --- | --- |
| **Triệu chứng quan sát được** | Hàm, lớp hay nhóm file nào khó đọc/sửa? Có bằng chứng cụ thể gì? |
| **Tình huống thay đổi** | Yêu cầu thực tế nào đang khiến việc sửa khó? |
| **Quy tắc/ràng buộc bắt buộc** | Những điều kiện, trạng thái và bất biến nào phải giữ nguyên? |
| **Chi phí do cách tổ chức** | Đâu là sự sao chép, phụ thuộc sai, điều kiện không liên quan, hoặc gián tiếp thừa? |
| **Giả thuyết khác** | Có cách giải thích nào cho thấy cấu trúc hiện tại là hợp lý không? |
| **Nguồn kiểm chứng** | PR cũ, test, call graph, chuyên gia nghiệp vụ, số liệu churn/complexity? |
| **Thay đổi đề xuất** | Ai sẽ sở hữu chính sách? Thành phần nào chỉ tiêu thụ hoặc điều phối? |
| **Bảo đảm hành vi** | Những test nào chứng minh quy tắc và ngoại lệ còn đúng? |
| **Tiêu chí thành công** | Với một yêu cầu tương tự, số điểm quyết định cần sửa và rủi ro bỏ sót giảm như thế nào? |

Mục tiêu của mẫu này là biến lời nhận xét “code này quá phức tạp” thành một **giả thuyết có thể kiểm chứng**, đồng thời tránh loại bỏ những quy tắc khiến sản phẩm hoạt động đúng.

## Ghi nhớ

- **Phức tạp vốn có** là điều hệ thống phải giải quyết theo yêu cầu; **phức tạp phát sinh** là ma sát do một lựa chọn thiết kế hoặc cách viết mã. Hai loại thường cùng tồn tại.
- **Code smell không chỉ ra nguyên nhân một cách tự động**: Long Method, Large Class, Duplicate Code, Feature Envy hay Shotgun Surgery đều phải được xem trong ngữ cảnh thay đổi cụ thể.
- **Chỉ số mã không thay thế chẩn đoán.** Dùng chúng cùng test, lịch sử sửa đổi, mô hình dữ liệu, phụ thuộc và bằng chứng nghiệp vụ.
- **Refactoring tốt bảo toàn hành vi, giữ rõ quy tắc cần thiết và làm chi phí sửa đổi hợp lý hơn.** Mã ngắn hoặc nhiều lớp hơn chưa chắc bảo trì tốt hơn.

Khi gặp đoạn code khó, hãy đặt hai câu hỏi theo thứ tự: **“Phần khó nào là yêu cầu buộc ta phải xử lý?”** rồi **“Phần khó nào xuất hiện chỉ vì chúng ta đã tổ chức mã theo cách này?”**. Câu trả lời sẽ dẫn đến hướng refactoring có cơ sở hơn việc sửa máy móc theo tên code smell.
