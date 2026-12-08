# Nhận diện nhiều dấu hiệu có thể cùng xuất hiện tại một điểm

Một hàm xử lý đơn hàng có thể **dài**, chứa **logic trùng lặp** và liên tục đọc thuộc tính của đối tượng khác. Lớp chứa hàm đó có thể còn phải sửa ở nhiều nơi mỗi khi quy tắc giá thay đổi. Nếu reviewer chỉ gắn một nhãn, họ có nguy cơ bỏ sót rủi ro; nếu gắn tất cả nhãn ngay lập tức, họ có nguy cơ chẩn đoán quá mức và refactor sai chỗ.

Bài này thuộc chương **Tư duy chẩn đoán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Trong module, ta học nhận diện **Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery** để hiểu rủi ro về trách nhiệm và khả năng bảo trì; sau đó kiểm chứng bằng **ngữ cảnh, test và chỉ số** trước khi chọn refactoring. Trọng tâm của bài là một thực tế quan trọng: **nhiều code smell có thể cùng xuất hiện tại một vị trí, nhưng mỗi smell mô tả một chiều khác nhau của thiết kế và cần bằng chứng riêng**.

## 1. Hiểu đúng “một điểm” và “nhiều dấu hiệu”

“Một điểm” trong review có thể là một đoạn mã, một phương thức, một lớp, một luồng nghiệp vụ hoặc điểm tập trung của các thay đổi. Nó không nhất thiết là một dòng lệnh. Ví dụ, khi mở phương thức `checkout()`, reviewer có thể quan sát:

- **Ngay trong phương thức:** nhiều bước xử lý và điều kiện nghiệp vụ trộn lẫn, gợi ý **Long Method**.
- **Trong quan hệ giữa hai phương thức:** cùng thuật toán tính ưu đãi được lặp ở `checkout()` và `preview()`, gợi ý **Duplicate Code**.
- **Tại ranh giới đối tượng:** phương thức dùng nhiều dữ liệu của `Customer` để đưa ra quyết định vốn có thể thuộc về chính `Customer` hoặc một chính sách giá, gợi ý **Feature Envy**.
- **Ở phạm vi lớp:** `OrderService` có quá nhiều nhóm trách nhiệm thay đổi độc lập, có thể gợi ý **Large Class** sau khi kiểm tra toàn lớp.
- **Qua lịch sử thay đổi:** một thay đổi về chiết khấu luôn kéo theo sửa nhiều module, có thể gợi ý **Shotgun Surgery**.

Như vậy, tên gọi “điểm nóng” chỉ vị trí **bắt đầu điều tra**. Không thể kết luận toàn bộ năm smell từ duy nhất một đoạn code.

| Code smell | Đơn vị quan sát có ích | Câu hỏi quan trọng nhất |
| --- | --- | --- |
| **Long Method** | Một phương thức và các nhánh điều khiển | Có quá nhiều bước hoặc trách nhiệm khiến người đọc khó nắm hành vi không? |
| **Large Class** | Cả lớp, các nhóm field/method và phụ thuộc | Lớp có nhiều lý do thay đổi **không cùng một trách nhiệm** không? |
| **Duplicate Code** | Ít nhất hai đoạn mã/quy tắc | Hai nơi có đang duy trì **cùng một tri thức nghiệp vụ** không? |
| **Feature Envy** | Một phương thức và quan hệ sở hữu hành vi/dữ liệu | Logic có đang nằm xa nơi sở hữu quy tắc hoặc dữ liệu nó phụ thuộc không? |
| **Shotgun Surgery** | Một loại yêu cầu thay đổi, các file bị ảnh hưởng theo thời gian | Thay đổi nhỏ ở một quy tắc có thường xuyên lan sang nhiều nơi một cách không cần thiết không? |

**Nguyên tắc:** Một dấu hiệu có thể dẫn đến việc phát hiện dấu hiệu khác; không vì vậy mà coi chúng đồng nghĩa. **Duplicate Code** mô tả sự lặp lại, còn **Shotgun Surgery** mô tả độ phân tán của việc sửa đổi. Chúng có thể liên quan chặt chẽ nhưng không bắt buộc cùng xuất hiện.

## 2. Ví dụ xuyên suốt: checkout vừa dài, vừa biết quá nhiều

Giả sử hệ thống bán hàng có quy tắc:

1. Khách **GOLD** đang hoạt động và có từ **500 điểm** được giảm **10%** tiền hàng.
2. Giao hàng đến vùng `REMOTE` cộng **50.000 VND**.
3. Checkout cần giữ tồn kho, lưu đơn và gửi biên nhận. Preview chỉ tính giá, không gây side effect.

Đoạn TypeScript dưới đây minh họa một phần của `OrderService`. Để tập trung vào thiết kế, giả định dữ liệu sản phẩm đã được xác thực giá và số lượng tại ranh giới đầu vào; hệ thống thực tế vẫn phải bảo đảm các điều kiện đó ở nơi phù hợp.

~~~typescript
type Customer = {
  id: string;
  tier: "STANDARD" | "GOLD";
  active: boolean;
  points: number;
};

type Cart = {
  customer: Customer;
  deliveryZone: "LOCAL" | "REMOTE";
  lines: Array<{ productId: string; unitPriceVnd: number; quantity: number }>;
};

interface Inventory {
  reserve(lines: Cart["lines"]): Promise<void>;
}
interface OrderRepository {
  save(data: { customerId: string; totalVnd: number }): Promise<void>;
}
interface Mailer {
  sendReceipt(customerId: string, totalVnd: number): Promise<void>;
}

class OrderService {
  constructor(
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
    private readonly mailer: Mailer
  ) {}

  preview(cart: Cart): number {
    const subtotal = cart.lines.reduce(
      (sum, line) => sum + line.unitPriceVnd * line.quantity,
      0
    );
    let total = subtotal;
    if (
      cart.customer.tier === "GOLD" &&
      cart.customer.active &&
      cart.customer.points >= 500
    ) {
      total = Math.round(subtotal * 0.9);
    }
    if (cart.deliveryZone === "REMOTE") total += 50_000;
    return total;
  }

  async checkout(cart: Cart): Promise<number> {
    if (cart.lines.length === 0) {
      throw new Error("Cart is empty");
    }
    if (!cart.customer.active) {
      throw new Error("Customer is inactive");
    }

    let subtotal = 0;
    for (const line of cart.lines) {
      subtotal += line.unitPriceVnd * line.quantity;
    }
    let total = subtotal;
    if (
      cart.customer.tier === "GOLD" &&
      cart.customer.active &&
      cart.customer.points >= 500
    ) {
      total = Math.round(subtotal * 0.9);
    }
    if (cart.deliveryZone === "REMOTE") {
      total += 50_000;
    }

    await this.inventory.reserve(cart.lines);
    await this.orders.save({
      customerId: cart.customer.id,
      totalVnd: total
    });
    await this.mailer.sendReceipt(cart.customer.id, total);
    return total;
  }
}
~~~

Trong ví dụ, `checkout()` làm **xác thực điều kiện nghiệp vụ, tính tiền, giữ tồn kho, lưu đơn và gửi biên nhận**. Cụm tính giá còn xuất hiện trong `preview()`. Logic giảm giá trực tiếp đọc ba thuộc tính của `Customer`. Những quan sát này đủ để hình thành **giả thuyết**, nhưng kết luận và hướng sửa phải đi tiếp qua các bước sau.

### 2.1. Gắn nhãn kèm mức độ chắc chắn

| Nhận xét ban đầu | Bằng chứng có ngay | Chưa thể suy ra từ đoạn mã | Kết luận tạm thời |
| --- | --- | --- | --- |
| `checkout()` có nhiều lý do chỉnh sửa | Một phương thức kết hợp tính giá và các side effect | Việc tách ra có chắc làm luồng nghiệp vụ dễ hiểu hơn trong hệ thống này? | **Long Method: ứng viên mạnh**, cần xem độ phức tạp và mục tiêu thiết kế |
| `preview()` và `checkout()` cùng tính giá | Hai nơi nhân giá với số lượng, áp dụng mức giảm và phí vùng xa | Hai luồng có bắt buộc dùng cùng snapshot giá và chính sách không? | **Duplicate Code: có bằng chứng**, xác nhận cùng quy tắc trước khi dùng chung |
| Checkout đọc `tier`, `active`, `points` để tính ưu đãi | Một thành phần ứng dụng truy cập nhiều thuộc tính khách hàng | Quyền quyết định ưu đãi thuộc `Customer`, `PricingPolicy` hay một domain service? | **Feature Envy: nghi vấn**, cần xác nhận quyền sở hữu nghiệp vụ |
| `OrderService` là **Large Class** | Chỉ thấy constructor và hai phương thức | Toàn lớp còn có những nhóm trách nhiệm độc lập nào? | **Chưa đủ bằng chứng** |
| Đây là **Shotgun Surgery** | Có phép tính giống nhau ở hai phương thức | Khi một chính sách đổi, có thật phải sửa nhiều module không? | **Chưa đủ bằng chứng**, cần xem phạm vi thay đổi thực tế |

**Một code location có thể sinh ra nhiều ticket hoặc một ticket có nhiều quan sát**, nhưng không nên “đếm đủ năm smell” chỉ để làm báo cáo trông nghiêm trọng. Mỗi nhãn phải có bằng chứng phù hợp với đơn vị quan sát của nó.

## 3. Từ dấu hiệu chồng lấn đến giả thuyết nguyên nhân

Ta có thể hình dung các mối quan hệ chứ không chỉ danh sách smell:

~~~mermaid
flowchart TD
  A["checkout(): nơi review bắt đầu"] --> B["Nhiều bước + side effect"]
  A --> C["Quy tắc giá lặp với preview()"]
  A --> D["Đọc nhiều dữ liệu Customer"]
  B --> E["Long Method?"]
  C --> F["Duplicate Code?"]
  D --> G["Feature Envy?"]
  C -.->|Nếu thay đổi thường lan rộng| H["Shotgun Surgery?"]
  B -.->|Nếu toàn lớp chứa nhiều trách nhiệm| I["Large Class?"]
~~~

Các mũi tên nét liền chỉ **dấu hiệu có thể quan sát trong mã**, còn mũi tên nét đứt biểu thị **giả thuyết cần thêm bằng chứng ngoài đoạn code**. Sơ đồ không khẳng định quan hệ nguyên nhân chắc chắn.

### 3.1. Các dấu hiệu có thể có chung nguyên nhân

Ví dụ, nếu chính sách giá không có nơi sở hữu rõ ràng, mỗi luồng tự tính phí, dẫn đến:

- **Duplicate Code** vì một quy tắc được sao chép.
- **Shotgun Surgery** nếu mỗi lần đổi phí phải sửa nhiều luồng và các điểm sửa đó không cần thiết về mặt kiến trúc.
- **Long Method** nếu mỗi luồng vừa tính giá vừa điều phối nhiều công việc.

Một hướng cải thiện **có thể** giải quyết nhiều triệu chứng: tạo nơi tính giá chung, có hợp đồng rõ ràng và test ổn định. Song điều đó không tự động giải quyết tất cả: lớp vẫn có thể quá nhiều trách nhiệm, hoặc các thao tác giữ kho và gửi email vẫn đan xen khó theo dõi.

### 3.2. Các dấu hiệu có thể độc lập

Một `Large Class` có thể chứa nhiều phương thức nhỏ, hoàn toàn **không** có `Long Method`. Một `Long Method` có thể không sao chép logic ở đâu. Một hàm ngắn, rõ ràng vẫn có thể là `Feature Envy` nếu hành vi thuộc về đối tượng khác. `Shotgun Surgery` có thể xuất hiện khi không có đoạn code giống hệt nào, chẳng hạn cùng một quy tắc được mã hóa khác nhau trong nhiều lớp.

Điều cần tìm là **đơn vị tri thức hoặc trách nhiệm đang bị đặt sai chỗ**, không phải chỉ số lượng nhãn.

## 4. Cách xác minh từng giả thuyết trên cùng một điểm nóng

### 4.1. Long Method: nhìn trách nhiệm, không chỉ đếm dòng

Ở `checkout()`, reviewer có thể đánh dấu từng pha:

`kiểm tra điều kiện → tính subtotal → áp dụng ưu đãi → tính phí giao → giữ kho → lưu đơn → gửi mail`.

Hỏi liệu người đọc có phải giữ quá nhiều chi tiết trong đầu để hiểu mục tiêu `checkout` không; mỗi pha có thể đặt tên rõ và được test độc lập không; điều kiện lồng nhau, lỗi giao dịch và rollback có làm thay đổi khó an toàn không. **Số dòng, cyclomatic complexity hay cognitive complexity** có thể giúp tìm điểm nóng, nhưng không có ngưỡng thần kỳ.

Điểm cần lưu ý: `checkout()` là một **application service**; nhiệm vụ điều phối giữ tồn kho, lưu đơn và gửi thông báo có thể đúng ở tầng ứng dụng. Vấn đề đáng xem xét là nó còn **tự triển khai chính sách giá** và trộn các mức trừu tượng, chứ không phải cứ gọi ba dependency là sai thiết kế.

### 4.2. Duplicate Code: kiểm tra “cùng ý nghĩa” trước khi trích xuất

Hai nơi tính giá trông giống nhau. Để xác nhận chúng là bản sao nguy hiểm, cần hỏi:

1. Preview và checkout có dùng **cùng chính sách giảm giá/phí giao** không?
2. Preview là ước tính hay cam kết giá? Giá có được khóa theo thời điểm, coupon hoặc version chính sách không?
3. Có ngoại lệ nào khiến hai luồng **cố ý khác nhau** không?
4. Khi quy tắc đổi, trước đây hai nơi có thường phải sửa đồng thời không?

Nếu yêu cầu xác nhận hai luồng chia sẻ một quy tắc, việc dùng một hàm tính giá thuần có thể giảm phân kỳ. Nếu preview dùng giá ước tính và checkout chốt giá theo snapshot khác, ép hai luồng sử dụng chung một hàm không có tham số hoặc chính sách phân biệt có thể gây bug mới. **Giống cú pháp** không đồng nghĩa **giống trách nhiệm**.

### 4.3. Feature Envy: xác định chủ sở hữu hành vi

Điều kiện `customer.tier === "GOLD" && customer.active && customer.points >= 500` sử dụng nhiều thuộc tính của `Customer`. Có hai thiết kế hợp lý tùy miền:

- Nếu tư cách thành viên và điều kiện hưởng ưu đãi là **bất biến do Customer quản lý**, một phương thức như `customer.isEligibleForGoldDiscount()` có thể phù hợp.
- Nếu ưu đãi phụ thuộc chương trình khuyến mãi, thời gian, kênh bán, vùng giao hàng và phiên bản chính sách, **PricingPolicy/PromotionPolicy** có thể là nơi sở hữu hợp lý hơn, còn `Customer` chỉ cung cấp dữ liệu.

Đừng mặc định “hàm đọc nhiều field của đối tượng X thì chuyển hàm sang X”. Cần xem encapsulation, phạm vi quyền truy cập, tính ổn định của miền và hướng phụ thuộc. Di chuyển sai có thể tạo coupling mới hoặc khiến `Customer` biết quá nhiều về đơn hàng.

### 4.4. Large Class: cần nhìn toàn lớp và lịch sử thay đổi

Hai phương thức trong ví dụ **không đủ** để gọi `OrderService` là Large Class. Cần kiểm tra xem toàn lớp có đang xử lý thêm hoàn tiền, đồng bộ đối tác, chăm sóc khách hàng, lịch giao, email marketing… và các nhóm trách nhiệm này có thay đổi độc lập không.

Có thể dùng bảng kiểm tra:

| Câu hỏi | Bằng chứng hữu ích |
| --- | --- |
| Những nhóm field/method nào thường đi cùng nhau? | Phân nhóm trách nhiệm theo use case, quan hệ field-method |
| Một yêu cầu thay đổi đơn lẻ thường tác động đến nhóm nào? | Commit/PR theo thời gian |
| Test của lớp phải mock nhiều hệ thống không liên quan không? | Chi phí setup, tính cô lập và khả năng xác định nguyên nhân lỗi |
| Có hai hoặc nhiều lý do thay đổi độc lập trong lớp không? | Quy tắc giá, quyền truy cập, hậu cần, gửi thông báo… |

Lớp nhiều dòng vì dữ liệu ánh xạ, mã sinh tự động hay một thuật toán phức tạp duy nhất không mặc nhiên là Large Class theo nghĩa trách nhiệm thiết kế.

### 4.5. Shotgun Surgery: theo dấu một yêu cầu thay đổi

Hãy giả sử có **tình huống minh họa**, cần kiểm chứng trong dự án thật: lần đổi giảm giá GOLD từ 10% sang 8%, nhóm phải sửa `OrderService.preview()`, `OrderService.checkout()`, `InvoiceRenderer`, `PromotionEmail` và một job tính doanh thu, vì từng nơi **tự triển khai cách tính**. Nếu số điểm sửa là hậu quả của việc phân tán cùng quy tắc, đây là bằng chứng khá mạnh của `Shotgun Surgery`.

Nhưng nếu cùng PR chỉ cập nhật API, tài liệu, test, giao diện hiển thị và migration tương thích với một thay đổi hợp đồng, số file lớn **chưa đủ** để kết luận smell. Ta cần xác định **quy tắc bị phân tán hay chỉ các thành phần phụ thuộc hợp lệ phải cùng cập nhật**.

Quan sát đáng tin cậy gồm lịch sử hai hoặc ba thay đổi cùng loại, các phần triển khai quy tắc trùng/lệch nhau, bug do bỏ quên một điểm sửa và chi phí đồng bộ thực tế. Nếu chưa có dữ liệu lịch sử, nên ghi “nguy cơ Shotgun Surgery” thay vì kết luận chắc chắn.

## 5. Chẩn đoán đa nhãn bằng ngữ cảnh, test và chỉ số

Một quy trình hiệu quả tách **quan sát → giả thuyết → kiểm chứng → quyết định**. Điều đó giữ cho cuộc review có thể phản biện được.

### Bước 1 — Mô tả hành vi phải được giữ

Ghi rõ hợp đồng nghiệp vụ của checkout: ai được giảm giá, mức giảm, cách làm tròn, phí giao, thời điểm lấy giá, khả năng hủy giữ kho và thứ tự các side effect. Đừng bắt đầu bằng “tách hàm này thành năm hàm” khi chưa biết hành vi nào phải được bảo vệ.

Với ví dụ trên, có thể đặt các trường hợp:

| Đầu vào hợp lệ | Tiền hàng | Giảm giá | Phí giao | Tổng dự kiến |
| --- | ---: | ---: | ---: | ---: |
| STANDARD, LOCAL, 2 sản phẩm × 100.000 VND | 200.000 | 0 | 0 | 200.000 |
| GOLD active, 500 điểm, LOCAL, 2 × 100.000 VND | 200.000 | 20.000 | 0 | 180.000 |
| GOLD active, 500 điểm, REMOTE, 2 × 100.000 VND | 200.000 | 20.000 | 50.000 | 230.000 |
| GOLD active, **499** điểm, REMOTE, 2 × 100.000 VND | 200.000 | 0 | 50.000 | 250.000 |

Đây là test dữ liệu minh họa theo **quy tắc giả định của bài**. Ở dự án thực tế phải đối chiếu đặc tả; không lấy hành vi hiện tại của code làm chuẩn nếu code vốn đã sai.

### Bước 2 — Viết test ở ranh giới thích hợp

Trước refactor, nên có test **tính giá** cho các giá trị biên (499/500 điểm, LOCAL/REMOTE, tư cách active), test **checkout** cho lưu đơn và giữ kho, và test đảm bảo **preview không tạo side effect**. Nếu preview và checkout theo đặc tả phải báo cùng giá tại cùng thời điểm, thêm kiểm tra đối chiếu cho trường hợp đó.

Ví dụ một phần test cho hàm tính giá được tách ra sau này:

~~~typescript
const goldRemoteCart: Cart = {
  customer: {
    id: "c-1", tier: "GOLD", active: true, points: 500
  },
  deliveryZone: "REMOTE",
  lines: [{ productId: "p-1", unitPriceVnd: 100_000, quantity: 2 }]
};

expect(quoteTotalVnd(goldRemoteCart)).toBe(230_000);
expect(
  quoteTotalVnd({
    ...goldRemoteCart,
    customer: { ...goldRemoteCart.customer, points: 499 }
  })
).toBe(250_000);
~~~

`quoteTotalVnd()` là **hàm mục tiêu sau khi tách**, được định nghĩa ở phần refactoring bên dưới; đoạn trên nhằm minh họa các test có ý nghĩa. Không dùng một snapshot test khổng lồ để thay thế việc kiểm tra các bất biến nghiệp vụ quan trọng.

### Bước 3 — Thu thập bằng chứng ở nhiều phạm vi

| Nguồn bằng chứng | Giúp xác minh | Giới hạn cần nhớ |
| --- | --- | --- |
| Đọc luồng điều khiển và phân trách nhiệm | Long Method, Feature Envy | Ý kiến đọc mã cần đối chiếu miền nghiệp vụ |
| So sánh hai hay nhiều đoạn xử lý | Duplicate Code | Cú pháp giống không bảo đảm nghĩa giống |
| Phân nhóm method/field của toàn lớp | Large Class | Số method hoặc số dòng không quyết định trách nhiệm |
| Lịch sử PR/commit theo **cùng loại thay đổi** | Shotgun Surgery, Duplicate Code | Commit sửa nhiều file có thể vì cập nhật hợp đồng hợp lệ |
| Unit/integration test, test biên | Giữ hành vi đúng trước/sau refactor, phát hiện phân kỳ | Test xanh không chứng minh thiết kế tốt |
| Complexity, duplication %, fan-out, coupling, change frequency | Tìm vùng đáng điều tra và so sánh tác động | Không lấy ngưỡng một chỉ số làm “bằng chứng duy nhất” |

Không cần chạy mọi công cụ cho mọi hàm. Hãy chọn bằng chứng có thể **bác bỏ hoặc củng cố** giả thuyết đang xem xét.

### Bước 4 — Tách quan sát chắc chắn khỏi suy đoán

Ví dụ về ghi chú review có trách nhiệm:

> **Quan sát:** `preview()` và `checkout()` đang triển khai cùng điều kiện GOLD và cùng cách tính phí vùng xa. **Giả thuyết:** đây là Duplicate Code dễ gây phân kỳ khi đổi chính sách. **Cần xác minh:** hai luồng có cùng quy tắc giá và cùng thời điểm chốt giá hay không. **Kiểm chứng dự kiến:** test biên 499/500 điểm, LOCAL/REMOTE và tra lịch sử các lần thay đổi giá.

Ghi chú chưa đủ căn cứ sẽ là: “Lớp quá lớn, có Feature Envy và Shotgun Surgery; chuyển hết logic sang Customer.” Lời nhận xét đó vừa kết luận nhiều nhãn chưa xác minh vừa chọn vị trí refactor trước khi biết người sở hữu quy tắc.

### Bước 5 — Đánh giá rủi ro theo thay đổi dự kiến

Ưu tiên không theo **số smell tìm được**, mà theo mức gây khó trong những thay đổi có khả năng xảy ra. Cân nhắc:

- Quy tắc có thay đổi thường xuyên không? Mỗi lần sửa mất bao nhiêu công và thường phải chạm mấy điểm?
- Đã có bug do bỏ sót cập nhật hoặc test khó viết chưa?
- Có giao dịch, side effect, tương tranh hoặc hợp đồng bên ngoài nào làm refactor rủi ro không?
- Có test bảo vệ các nhánh chính chưa, và còn khoảng trống nào?
- Thay đổi kiến trúc đề xuất có làm đơn giản hơn **đối với người sử dụng API** không?

Một hàm dài nhưng ổn định, được kiểm thử tốt có thể có ưu tiên thấp hơn hai bản sao nhỏ của chính sách giá đang thay đổi hàng tuần. Không cần “xử lý” mọi cảnh báo cùng một lúc.

## 6. Refactor khi các dấu hiệu liên quan nhau

Nếu xác nhận `preview` và `checkout` chia sẻ một chính sách giá, điểm bắt đầu tương đối an toàn là **trích xuất phép tính thuần**. Ví dụ:

~~~typescript
function quoteTotalVnd(cart: Cart): number {
  const subtotal = cart.lines.reduce(
    (sum, line) => sum + line.unitPriceVnd * line.quantity,
    0
  );

  const customer = cart.customer;
  const eligible =
    customer.tier === "GOLD" &&
    customer.active &&
    customer.points >= 500;

  const afterDiscount = eligible
    ? Math.round(subtotal * 0.9)
    : subtotal;

  return afterDiscount +
    (cart.deliveryZone === "REMOTE" ? 50_000 : 0);
}
~~~

Khi đó, `preview()` có thể chỉ trả `quoteTotalVnd(cart)`; `checkout()` dùng cùng hàm sau các bước kiểm tra đầu vào và trước thao tác giữ kho/lưu đơn. Việc này **giảm một nguyên nhân trùng lặp**, đồng thời cho phép test logic giá riêng khỏi database và email.

Tuy nhiên, hàm thuần mới vẫn **biết chi tiết của Customer**. Đây không nhất thiết là lỗi còn sót: nếu `quoteTotalVnd` thuộc tầng chính sách giá, việc dùng dữ liệu khách hàng có thể đúng. Chỉ cân nhắc `Move Method`, `Extract Class` hoặc một `DiscountPolicy` khi có đủ căn cứ về **đối tượng sở hữu bất biến** và **hướng phụ thuộc**.

Một lộ trình refactor có kiểm soát:

1. **Khóa hành vi:** thêm test biên và test side effect cần thiết; xác định hành vi preview/checkout có được phép khác nhau trong trường hợp nào.
2. **Tách phần thuần:** dùng **Extract Function/Method** cho tính giá; giữ thay đổi nhỏ để so sánh đầu ra trước/sau.
3. **Làm rõ người sở hữu chính sách:** nếu chính sách thuộc `Customer`, cân nhắc chuyển kiểm tra đủ điều kiện vào domain object; nếu thuộc chương trình giá, đóng gói trong `PricingPolicy`.
4. **Đơn giản hóa điều phối:** để `checkout` trình bày trình tự ứng dụng ở mức cao, còn lỗi giao dịch, idempotency và gửi thông báo được xử lý theo hợp đồng hệ thống.
5. **Chỉ khi có bằng chứng:** nếu cả lớp có nhiều nhóm trách nhiệm độc lập, cân nhắc **Extract Class**; nếu nhiều module duy trì cùng quy tắc, gom tri thức theo ranh giới hợp lý để giảm **Shotgun Surgery**.
6. **Đo lại tác động:** lặp test, xem một thay đổi chính sách mẫu cần sửa ở mấy nơi và reviewer có thể hiểu luồng nhanh hơn không.

Đừng mặc định một lần refactor là đủ chữa mọi smell. Trích xuất `quoteTotalVnd()` có thể giảm Duplicate Code nhưng nếu API mới buộc các lớp khác gọi chéo không hợp lý thì coupling lại tăng. Gom mọi thứ vào một `Utils` chung cũng có thể làm việc sở hữu chính sách mờ hơn.

### Các đánh đổi không nên bỏ qua

| Lựa chọn | Lợi ích có thể có | Nguy cơ nếu áp dụng máy móc |
| --- | --- | --- |
| **Extract Function** từ `checkout` | Tách phần thuần để test, giảm mức trừu tượng lẫn lộn | Quá nhiều hàm trung gian làm khó lần theo luồng |
| **Consolidate Duplicate Logic** | Chỉ còn một nơi sửa quy tắc chung | Gộp nhầm hai chính sách được phép khác nhau |
| **Move Method** sang `Customer` | Đưa quy tắc gần dữ liệu và bất biến của Customer | Customer bị ép phụ thuộc giá, vận chuyển hoặc chương trình khuyến mãi |
| **Extract Class / PricingPolicy** | Chia trách nhiệm, làm rõ ranh giới miền | Tạo lớp trung gian rỗng ý nghĩa hoặc coupling hai chiều |
| **Tập trung hóa quy tắc thay đổi rộng** | Giảm số điểm triển khai phải sửa khi đổi một quy tắc | Tạo nút phụ thuộc chung quá lớn hoặc che mất khác biệt giữa các ngữ cảnh |

Mục tiêu là **giảm chi phí thay đổi mà vẫn giữ hành vi đúng**, không phải tối đa hóa số kỹ thuật refactoring đã áp dụng.

## 7. Tránh nhầm “nhiều smell” với “nhiều lỗi”

Code smell là **dấu hiệu về thiết kế và bảo trì**, không tự động là lỗi chức năng hay lỗ hổng bảo mật. Một hàm vừa Long Method vừa Duplicate Code vẫn có thể trả kết quả chính xác theo đặc tả. Ngược lại, một hàm rất ngắn vẫn có thể tính sai tiền hoặc thiếu kiểm tra quyền.

Khi có nhiều loại phát hiện ở cùng điểm nóng, hãy ghi riêng:

| Phát hiện | Căn cứ xác nhận | Hướng xử lý |
| --- | --- | --- |
| **Bug chức năng** | Kết quả thực tế khác đặc tả với một đầu vào xác định | Sửa hành vi và thêm regression test |
| **Lỗ hổng bảo mật** | Luồng dữ liệu/ủy quyền tạo khả năng truy cập hoặc tác động trái phép | Khắc phục kiểm soát bảo mật và xác minh rủi ro |
| **Code smell** | Cấu trúc gây khó hiểu, khó kiểm thử hoặc khó thay đổi, có ngữ cảnh/bằng chứng | Chọn refactoring có lợi ích và giới hạn rõ |
| **Lỗi định dạng** | Style lệch quy ước, không đổi ngữ nghĩa | Dùng formatter/linter style |

Ví dụ, nếu điều kiện giảm giá ở `preview` là `points > 500`, còn ở `checkout` là `points >= 500`, trong khi hợp đồng yêu cầu `>= 500`, lúc này có **bug đã có thể kiểm chứng**, **Duplicate Code** và **nguy cơ phân kỳ** cùng xuất hiện. Cần làm rõ hợp đồng, tái hiện bug ở 500 điểm, sửa tính đúng đắn và giữ test trước khi mở rộng refactor. Sửa việc lặp logic mà không đối chiếu đặc tả có thể vô tình làm hai luồng cùng trả **một kết quả sai**.

## 8. Bài luyện: phân loại mà không kết luận quá tay

**Tình huống A.** Một lớp `ReportManager` có 1.200 dòng. Nó sinh báo cáo PDF, gửi email, xử lý quyền xem báo cáo và lưu lịch chạy. Phần sinh PDF có một hàm 180 dòng chứa nhiều điều kiện phức tạp.

**Tình huống B.** Hai trang web có đoạn mã tương tự để format ngày nhưng dùng hai múi giờ khác nhau theo yêu cầu sản phẩm. Khi thay giao diện, cả hai trang đều cần cập nhật CSS.

**Tình huống C.** Hàm `calculatePrice` ngắn 12 dòng, trực tiếp đọc 8 field của `Customer`; trong ba PR gần đây, đổi quy tắc giá phải sửa bốn nơi, từng có một lần quên cập nhật.

**Tình huống D.** Một `OrderController` gọi `authService.authorize()`, `orderService.checkout()` và `responseMapper.toDto()`. Nó có ba dependency và 15 dòng code.

Thử điền nhãn **có bằng chứng / cần kiểm chứng / chưa đủ căn cứ** trước khi đọc gợi ý:

| Tình huống | Nhận định có cơ sở | Điều cần kiểm chứng tiếp |
| --- | --- | --- |
| **A** | **Large Class** là nghi vấn mạnh vì nhiều nhóm trách nhiệm; **Long Method** là nghi vấn tại phần sinh PDF | Các chức năng có thực sự thay đổi độc lập không? Hàm dài do chi tiết thuật toán bất khả phân hay trộn trách nhiệm? |
| **B** | Chưa đủ căn cứ để coi code giống nhau là **Duplicate Code** cần gộp; đổi CSS ở hai nơi chưa chắc là **Shotgun Surgery** | Chính sách múi giờ có cố ý khác biệt không? Các cập nhật CSS có phải một quy tắc chung bị sao chép không? |
| **C** | Có **nghi vấn Feature Envy**; lịch sử bốn nơi sửa và một lần bỏ sót là **bằng chứng cần điều tra Shotgun Surgery** | Ai sở hữu quy tắc giá? Bốn nơi có cùng triển khai một quy tắc hay là các thành phần hợp lệ phải cùng cập nhật? |
| **D** | Chưa có bằng chứng cho **Long Method** hoặc **Feature Envy** chỉ vì số dependency | Controller có thực sự chỉ điều phối ở tầng phù hợp hay không? |

Ở **A**, hai smell có thể xuất hiện cùng lúc mà cần hai cấp độ can thiệp khác nhau. Ở **C**, điểm nóng ít dòng nhưng hệ quả bảo trì lớn; việc đếm dòng sẽ bỏ sót vấn đề. Ở **B** và **D**, gắn nhãn quá sớm có thể tạo ra refactoring vô ích.

## 9. Mẫu ghi nhận kết quả chẩn đoán

Khi tạo issue hoặc ghi nhận review, có thể dùng một khung ngắn:

~~~text
Vị trí bắt đầu: OrderService.checkout()
Hành vi cần giữ: Chính sách GOLD/REMOTE và side effect checkout

Quan sát được:
- checkout() kết hợp tính giá, giữ kho, lưu đơn, gửi biên nhận
- preview() và checkout() cùng triển khai chính sách giá

Giả thuyết có căn cứ:
- Long Method: nhiều mức trách nhiệm trong một phương thức
- Duplicate Code: cùng quy tắc tính giá được duy trì hai nơi

Cần xác minh thêm:
- Feature Envy: chủ sở hữu điều kiện ưu đãi là ai?
- Large Class: kiểm tra toàn OrderService
- Shotgun Surgery: kiểm tra lịch sử các lần sửa chính sách giá

Kiểm chứng:
- Test biên điểm thành viên và phí giao
- Test preview không có side effect
- Đối chiếu contract preview/checkout và các PR đổi chính sách

Hướng xử lý ứng viên:
- Extract Function cho tính giá thuần; chỉ Move Method/Extract Class
  khi quyền sở hữu trách nhiệm được xác nhận
~~~

Mẫu này buộc reviewer phân biệt **điều đã thấy**, **giả thuyết** và **bằng chứng còn thiếu**. Đồng thời, nó giúp người triển khai chọn thay đổi nhỏ, đo được tác động và có thể giải thích vì sao một refactoring là cần thiết.

## 10. Những điểm cần ghi nhớ

1. **Một vị trí có thể có nhiều smell:** Long Method, Duplicate Code và nghi vấn Feature Envy có thể xuất hiện đồng thời trong một luồng checkout.
2. **Mỗi nhãn cần phạm vi bằng chứng riêng:** Large Class đòi hỏi hiểu toàn lớp; Shotgun Surgery thường đòi hỏi bối cảnh nhiều lần thay đổi. Đừng suy ra chúng chỉ từ một đoạn mã.
3. **Nhiều triệu chứng có thể chung nguyên nhân:** một chính sách giá rải rác có thể làm tăng trùng lặp và số điểm cần sửa; xác định nơi sở hữu tri thức trước khi refactor.
4. **Test xác nhận hành vi, chỉ số gợi ý điều tra, ngữ cảnh quyết định thiết kế:** test xanh không phủ định smell; số dòng cao không tự xác nhận smell.
5. **Ưu tiên theo tác động:** một quy tắc thay đổi thường xuyên và dễ bỏ sót có thể đáng xử lý trước một lớp dài nhưng ổn định.
6. **Refactoring phải có giả thuyết và điểm kiểm chứng:** nêu rõ thay đổi dự kiến giảm chi phí gì, bảo vệ hợp đồng nào và kiểm tra lại ra sao.

Khả năng chẩn đoán tốt không nằm ở việc liệt kê càng nhiều tên code smell càng tốt. Nó nằm ở việc **nhìn thấy các dấu hiệu cùng lúc, tách chúng thành những giả thuyết có thể kiểm chứng, rồi giải quyết nguyên nhân phù hợp với hệ thống thực tế**.
