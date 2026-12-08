# Trách nhiệm của hàm, lớp và mô-đun trong một thiết kế

Một yêu cầu thường nghe rất đơn giản: “Thay mức giảm giá của khách hàng Gold từ 10% thành 12%”. Nhưng trong một hệ thống bán hàng, người lập trình có thể phải đọc một hàm dài vừa tính tiền, vừa lưu đơn, vừa định dạng email; sửa một lớp chứa mọi logic đặt hàng; rồi rà soát nhiều mô-đun cùng tự tính lại chiết khấu. Vấn đề không chỉ nằm ở độ dài mã. Câu hỏi căn bản hơn là: **ai chịu trách nhiệm cho quy tắc nào, và một lý do thay đổi sẽ tác động đến đâu?**

Phân chia trách nhiệm là nền tảng để hiểu các code smell như **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**. Bài học này giải thích trách nhiệm ở ba cấp **hàm, lớp, mô-đun**, cách chúng phối hợp và cách kiểm chứng một ranh giới thiết kế trước khi refactoring. Mục tiêu không phải tách mã càng nhỏ càng tốt mà là tổ chức mã để người khác có thể hiểu, sửa và kiểm thử đúng phần liên quan.

## 1. Kết quả học tập

Sau khi học, bạn có thể:

1. Giải thích trách nhiệm của hàm, lớp và mô-đun, đồng thời phân biệt “một trách nhiệm” với “chỉ làm một thao tác”.
2. Xác định phần nào nên sở hữu một quy tắc nghiệp vụ, phần nào nên điều phối quy trình, phần nào nên xử lý tích hợp kỹ thuật.
3. Dùng tính gắn kết (**cohesion**), mức phụ thuộc (**coupling**) và lý do thay đổi để đánh giá ranh giới thiết kế.
4. Liên hệ việc phân chia trách nhiệm với năm code smell thường gặp mà không kết luận máy móc từ số dòng hay số lớp.
5. Phân tích một tình huống thay đổi, chọn bước refactoring phù hợp và xác minh hành vi bằng test cùng bằng chứng thực tế.

## 2. “Trách nhiệm” thực sự có nghĩa là gì?

**Trách nhiệm (responsibility)** là một phần hành vi, quy tắc hoặc cam kết mà một thành phần được giao sở hữu và giữ đúng. Trong thiết kế phần mềm, một thành phần sở hữu trách nhiệm khi nó là nơi phù hợp để hiểu, kiểm soát và chỉnh sửa trách nhiệm đó.

Ví dụ, xét ba câu hỏi khác nhau trong quy trình đặt hàng:

- **Khách Gold được giảm bao nhiêu?** Đây là quyết định về **chính sách giá**.
- **Khi người dùng xác nhận đặt hàng, cần thực hiện những bước nào?** Đây là quyết định về **quy trình ứng dụng**.
- **Lưu đơn vào PostgreSQL như thế nào?** Đây là quyết định về **cách lưu trữ**.

Ba quyết định có thể xuất hiện trong cùng một luồng xử lý nhưng không nhất thiết nên nằm chung một thành phần. Chúng có **lý do thay đổi khác nhau**: chính sách kinh doanh đổi, quy trình đặt hàng đổi hoặc công nghệ lưu trữ đổi.

### 2.1. Nguyên tắc một trách nhiệm (Single Responsibility Principle)

Nguyên tắc một trách nhiệm, thường được viết tắt **SRP**, gợi ý rằng một thành phần nên có **một lý do thay đổi có tính gắn kết**. “Lý do” không phải một động từ hay một dòng mã, mà là một nhóm quyết định thuộc cùng mối quan tâm của hệ thống. Ở cấp lớp hoặc mô-đun, có thể nhận diện lý do thay đổi qua nhóm yêu cầu và chủ thể quyết định chúng, chẳng hạn bộ phận kinh doanh, vận hành hoặc nhóm quản lý tích hợp.

Một đối tượng đặt hàng có thể cần nhiều phương thức để duy trì vòng đời của đơn. Điều đó chưa vi phạm SRP nếu các phương thức cùng phục vụ trách nhiệm “quản lý trạng thái đơn hàng hợp lệ”. Ngược lại, một phương thức chỉ 15 dòng nhưng vừa xác định chính sách giá, vừa kết nối cơ sở dữ liệu, vừa tạo nội dung email có thể đã trộn ba lý do thay đổi.

**Câu hỏi gợi mở:** Khi yêu cầu X thay đổi, nơi nào nên là **nguồn quyết định duy nhất** cho hành vi X? Những nơi khác cần biết bao nhiêu về cách quyết định đó được thực hiện?

### 2.2. Phân biệt chức năng, thao tác và trách nhiệm

| Khái niệm | Ví dụ trong đặt hàng | Ý nghĩa thiết kế |
| --- | --- | --- |
| **Chức năng người dùng** | Khách nhấn “Đặt hàng” | Một luồng đầu cuối có thể cần nhiều thành phần phối hợp |
| **Thao tác kỹ thuật** | Đọc dữ liệu, cộng giá, ghi bản ghi, gửi email | Một bước thực hiện; chưa đủ để xác định ranh giới trách nhiệm |
| **Trách nhiệm thiết kế** | Áp dụng chính sách tính giá cho đơn hàng | Một nhóm quyết định nên có nơi sở hữu rõ ràng |
| **Lý do thay đổi** | Ban kinh doanh thay mức giảm giá Gold | Dùng để xem phần nào thực sự cần chỉnh sửa |

Vì vậy, “một hàm chỉ được gọi một hàm khác” không phải mục tiêu của thiết kế. Điều quan trọng là **mỗi ranh giới biểu đạt được một ý nghĩa** và tránh để những quyết định không liên quan bị dính chặt vào nhau.

## 3. Trách nhiệm của hàm: diễn đạt một việc có ý nghĩa

**Hàm (function/method)** là đơn vị nhỏ nhất trong ba cấp đang xét. Hàm nên thực hiện **một công việc mạch lạc ở một mức trừu tượng phù hợp**, có tên mô tả ý định và hợp đồng đầu vào/đầu ra đủ rõ để kiểm tra.

Một hàm tốt thường có các đặc điểm:

- **Tên nói được ý định:** chẳng hạn **calculateDiscountCents** tốt hơn **processData** khi mục đích thực sự là tính chiết khấu.
- **Đầu vào cần thiết được thể hiện rõ:** tránh phụ thuộc ngầm vào biến toàn cục hoặc trạng thái có thể thay đổi ở nơi khác nếu không cần thiết.
- **Đầu ra và tác dụng phụ dễ nhận biết:** hàm tính toán có thể không gây side effect; hàm lưu đơn rõ ràng sẽ có tác dụng phụ.
- **Các bước cùng mức ý nghĩa:** nếu tên hàm nói “tính tiền”, việc gửi email hoặc ghi database bên trong là dấu hiệu cần đặt câu hỏi.
- **Có thể kiểm chứng:** test có thể đưa đầu vào đại diện và xác nhận đầu ra/hành vi quan sát được, kể cả lỗi và điều kiện biên.

### 3.1. Ví dụ: hàm tính giá thuần túy

Giả sử đơn hàng chứa giá mỗi sản phẩm theo **số nguyên đơn vị xu** và số lượng nguyên dương; dữ liệu đầu vào đã được xác thực tại ranh giới nhận yêu cầu. Ví dụ chưa tính thuế, phí vận chuyển và mã giảm giá.

~~~ts
type CustomerTier = "regular" | "gold";

type LineItem = {
  unitPriceCents: number;
  quantity: number;
};

type DraftOrder = {
  items: LineItem[];
  customerTier: CustomerTier;
};

type PriceQuote = {
  subtotalCents: number;
  discountCents: number;
  payableCents: number;
};

function calculateDiscountCents(
  subtotalCents: number,
  tier: CustomerTier
): number {
  return tier === "gold" ? Math.round(subtotalCents * 0.1) : 0;
}

function quotePrice(draft: DraftOrder): PriceQuote {
  const subtotalCents = draft.items.reduce(
    (sum, item) => sum + item.unitPriceCents * item.quantity,
    0
  );
  const discountCents = calculateDiscountCents(
    subtotalCents,
    draft.customerTier
  );

  return {
    subtotalCents,
    discountCents,
    payableCents: subtotalCents - discountCents
  };
}
~~~

Hàm **calculateDiscountCents** tập trung quyết định về mức giảm; **quotePrice** kết hợp các thành phần giá thành một kết quả. Hai hàm có quan hệ trực tiếp và có thể cùng thuộc mô-đun chính sách giá. Việc tách này hữu ích khi mức giảm thay đổi độc lập với cách cộng giá sản phẩm. Trong một nghiệp vụ đơn giản hơn, giữ chung có thể vẫn đủ dễ hiểu.

Đây là những **hàm thuần (pure functions)** trong phạm vi giả định: cùng đầu vào cho cùng đầu ra, không gọi database hay gửi email. Tính thuần giúp unit test dễ viết, nhưng **không phải mọi hàm đều cần thuần**. Hàm lưu dữ liệu, gửi yêu cầu HTTP hoặc đọc đồng hồ hệ thống có side effect hợp lệ, miễn là tác dụng phụ được đặt ở nơi có trách nhiệm rõ ràng.

### 3.2. Hợp đồng của hàm quan trọng hơn độ dài

Khi phân trách nhiệm, cần chú ý hợp đồng: giá trị hợp lệ, điều kiện trước/sau, lỗi có thể xảy ra, làm tròn, thứ tự thao tác và tính bất biến. Ví dụ trên chỉ đúng khi đơn vị tiền tệ, kiểu số và quy tắc làm tròn được thống nhất. Dự án thật cần kiểm tra tràn giới hạn số nguyên, số âm, số lượng không hợp lệ và những quy định tiền tệ đặc thù.

Một hàm 80 dòng mô tả thuật toán tuyến tính, rõ ràng và ổn định có thể dễ bảo trì hơn nhiều hàm ngắn cần nhảy qua lại để hiểu. **Long Method** là tín hiệu để kiểm tra việc trộn trách nhiệm hoặc mức trừu tượng, không phải mệnh lệnh tách dựa trên một ngưỡng số dòng.

## 4. Trách nhiệm của lớp: sở hữu hành vi và bất biến liên quan

**Lớp (class)** phù hợp khi nhiều dữ liệu và hành vi cùng thuộc một khái niệm hoặc cần được phối hợp để bảo đảm **bất biến (invariant)**. Bất biến là điều phải luôn đúng trong các trạng thái hợp lệ của đối tượng: ví dụ, một đơn hàng đã hủy không được chuyển thẳng sang trạng thái hoàn tất nếu quy trình không cho phép.

Để đánh giá lớp, hãy hỏi:

1. Những phương thức có cùng phục vụ một mục đích hay đang đáp ứng nhiều lý do thay đổi khác nhau?
2. Dữ liệu nào cần được bảo vệ chung để giữ bất biến? Thành viên bên ngoài có đang chỉnh trực tiếp trạng thái mà không qua quy tắc?
3. Khi một quy tắc thay đổi, lớp này có phải nơi sở hữu tự nhiên của quy tắc đó không?
4. Những dependency của lớp là cần thiết cho trách nhiệm của nó, hay chỉ xuất hiện do dồn nhiều chức năng vào một chỗ?

### 4.1. Lớp vừa tính tiền, vừa lưu đơn, vừa gửi email

Đoạn mã sau là ví dụ cố ý gom nhiều quyết định vào một nơi:

~~~ts
class CheckoutService {
  constructor(
    private readonly database: DatabaseClient,
    private readonly mailer: MailClient
  ) {}

  async submit(draft: DraftOrder): Promise<string> {
    const subtotal = draft.items.reduce(
      (sum, item) => sum + item.unitPriceCents * item.quantity,
      0
    );

    const discount = draft.customerTier === "gold"
      ? Math.round(subtotal * 0.1)
      : 0;
    const total = subtotal - discount;

    const saved = await this.database.saveOrder(draft, total);
    const subject = "Xac nhan don hang " + saved.id;
    const body = "So tien thanh toan: " + total;
    await this.mailer.send(saved.email, subject, body);

    return saved.id;
  }
}
~~~

Ở đây, **DatabaseClient** và **MailClient** được xem là những kiểu tích hợp đã có trong hệ thống; đoạn mã nhằm bộc lộ cấu trúc trách nhiệm. Chỉ một yêu cầu đổi cách tính giảm giá có thể buộc mở lớp xử lý cả database và email. Yêu cầu đổi nội dung email cũng đụng vào lớp này. Khi lớp lớn thêm các nhánh về vận chuyển, khuyến mãi, lưu hóa đơn và hoàn tiền, rủi ro **Large Class** và **Long Method** tăng lên.

Điểm cần sửa không nhất thiết là “mỗi dòng thành một class”. Vấn đề cụ thể là: một thành phần đang trực tiếp **quyết định chính sách giá**, **điều phối đặt hàng** và **triển khai giao thức gửi thư**. Những quyết định đó thường thay đổi bởi các nguyên nhân khác nhau.

### 4.2. Phân vai: quy tắc riêng, điều phối riêng

Ta giữ các hàm tính giá ở phần trên, rồi tạo một lớp điều phối **use case đặt hàng**. Lớp này hiểu thứ tự các bước, nhưng không cần biết câu lệnh SQL hoặc chi tiết giao thức email.

~~~ts
type StoredOrder = {
  id: string;
  customerEmail: string;
  price: PriceQuote;
};

interface OrderRepository {
  save(draft: DraftOrder, price: PriceQuote): Promise<StoredOrder>;
}

interface ReceiptSender {
  send(order: StoredOrder): Promise<void>;
}

class PlaceOrder {
  constructor(
    private readonly orders: OrderRepository,
    private readonly receipts: ReceiptSender
  ) {}

  async execute(draft: DraftOrder): Promise<StoredOrder> {
    const price = quotePrice(draft);
    const order = await this.orders.save(draft, price);
    await this.receipts.send(order);
    return order;
  }
}
~~~

**PlaceOrder** chịu trách nhiệm **điều phối quy trình đặt hàng**: tính giá, yêu cầu lưu và yêu cầu phát biên nhận theo thứ tự. Gọi nhiều bước không tự động vi phạm SRP, bởi chúng cùng thuộc quyết định “quy trình đặt hàng diễn ra thế nào”. Các interface **OrderRepository** và **ReceiptSender** công khai điều mà use case cần, còn lớp triển khai cụ thể chịu trách nhiệm về database và gửi email.

Ví dụ trên đơn giản hóa quy trình xử lý lỗi. Nếu lưu thành công nhưng gửi email thất bại, đơn đã được tạo; trong sản phẩm thật phải xác định rõ nghiệp vụ muốn trả về lỗi, retry, dùng hàng đợi hay cơ chế transactional outbox. Việc xử lý tính nhất quán này là một phần trách nhiệm của quy trình ứng dụng, cần test phù hợp. Chỉ tách interface chưa giải quyết được vấn đề giao dịch phân tán.

Lớp không phải lựa chọn bắt buộc: nếu không cần giữ trạng thái hoặc đóng gói bất biến, một hàm nhận dependency tường minh cũng có thể đủ tốt. **Thiết kế lấy trách nhiệm làm trung tâm không đồng nghĩa mọi trách nhiệm phải có một lớp.**

## 5. Trách nhiệm của mô-đun: đặt ranh giới cho các quyết định liên quan

**Mô-đun (module)** là một đơn vị đóng gói có giao diện sử dụng rõ, chứa những hàm, lớp và kiểu dữ liệu phục vụ cùng một nhóm trách nhiệm. Tùy ngôn ngữ và dự án, mô-đun có thể là một file, package hoặc nhóm file được quản lý như một đơn vị; không nên mặc định **mỗi file là một mô-đun nghiệp vụ**.

Một mô-đun tốt giúp người dùng bên ngoài hiểu **mô-đun cung cấp gì** mà không cần biết **mô-đun làm điều đó như thế nào**. Ranh giới có giá trị khi nó gom những quyết định có xu hướng thay đổi cùng nhau và che giấu chi tiết có thể thay đổi độc lập.

Trong ví dụ đặt hàng, có thể hình dung các nhóm trách nhiệm sau:

| Mô-đun/vùng trách nhiệm | Sở hữu điều gì? | Không nên quyết định điều gì? |
| --- | --- | --- |
| **Pricing** – chính sách giá | Công thức tổng tiền, mức giảm, quy tắc làm tròn của giá | Cách gửi email hoặc câu lệnh SQL |
| **Ordering** – quy trình đặt hàng | Điều kiện thực hiện và trình tự của use case đặt hàng | Chi tiết thuật toán tính chiết khấu hay hạ tầng email |
| **Persistence adapter** | Cách ánh xạ và lưu dữ liệu đơn trong công nghệ cụ thể | Mức giảm của từng hạng khách |
| **Notification adapter** | Cách chuyển yêu cầu gửi biên nhận thành email/tin nhắn cụ thể | Quy tắc tiền phải trả của đơn |

Đây là **một thiết kế có thể phù hợp**, không phải sơ đồ phân tầng bắt buộc. Với ứng dụng rất nhỏ, một package chứa vài file rõ trách nhiệm là đủ. Khi số biến thể, nhóm phát triển hoặc vòng đời thay đổi tăng, ranh giới mô-đun mới cần chặt hơn.

### 5.1. Quan hệ phụ thuộc theo giao diện

~~~mermaid
flowchart TD
    UI["API / giao diện người dùng"] --> UC["Ordering: PlaceOrder"]
    UC --> Pricing["Pricing: quy tắc tính giá"]
    UC --> Repo["OrderRepository: giao diện cần dùng"]
    UC --> Sender["ReceiptSender: giao diện cần dùng"]
    Storage["Persistence adapter"] -. "hiện thực" .-> Repo
    Mail["Notification adapter"] -. "hiện thực" .-> Sender
~~~

Trong sơ đồ, **Ordering** phụ thuộc vào giao diện các khả năng cần dùng. Phần lưu trữ và phần gửi thư cung cấp triển khai cụ thể, được nối tại điểm khởi tạo ứng dụng. Hướng phụ thuộc ở đây nhằm bảo vệ quy tắc và quy trình khỏi chi tiết hạ tầng; nó không buộc mọi dự án phải áp dụng nguyên một kiến trúc nhiều tầng.

Nếu thay SMTP bằng dịch vụ gửi mail khác, phần thường đổi là **Notification adapter**. Nếu đổi mức giảm Gold, phần thường đổi là **Pricing**. Nếu quy trình mới yêu cầu kiểm tra tồn kho trước khi lưu đơn, **Ordering** cần điều phối thêm một bước. Khi cách tổ chức mã phản ánh các lý do thay đổi này, nhóm dễ biết nơi cần sửa và phạm vi test.

### 5.2. Giao diện công khai và chi tiết nội bộ

Ranh giới mô-đun giúp tránh việc nơi khác phải truy cập cấu trúc nội bộ để tính lại kết quả. Ví dụ:

~~~ts
// Phía sử dụng chỉ cần hợp đồng công khai:
const quote = quotePrice(draft);
console.log(quote.payableCents);

// Không nên để mọi nơi tự đọc tier rồi nhân 0.1
// nếu đó là cùng một chính sách giá dùng chung.
~~~

Đóng gói không chỉ là đặt thành viên thành **private**. Nó còn là tránh rò rỉ quyết định: nếu mọi nơi đều biết “Gold nhân với 0.1”, chính sách giá vẫn phân tán dù công thức nằm trong các hàm ngắn và file được đặt tên đẹp.

Mặt khác, ranh giới sai có thể gây hại: một “common-utils” chứa chính sách của nhiều domain sẽ trở thành điểm phụ thuộc rộng; một interface chỉ có một triển khai và không giải quyết biến động nào cũng có thể tăng độ phức tạp vô ích. Cần giữ mô-đun đủ tập trung để có **lý do tồn tại và thay đổi rõ ràng**.

## 6. Cohesion và coupling: hai góc nhìn để đánh giá trách nhiệm

**Cohesion (tính gắn kết)** mô tả mức độ các thành phần bên trong một hàm, lớp hoặc mô-đun liên quan với cùng mục đích. **Coupling (mức phụ thuộc)** mô tả một thành phần phải biết hoặc bị ảnh hưởng bởi thành phần khác nhiều đến đâu.

| Câu hỏi | Gắn kết tốt hơn thường thể hiện qua | Phụ thuộc đáng xem xét khi |
| --- | --- | --- |
| Tại sao các method này nằm chung? | Cùng phục vụ một bất biến hoặc nhóm chính sách | Mỗi method phụ thuộc nhiều chi tiết không liên quan ở lớp khác |
| Khi quy tắc X đổi thì sao? | Những phần sở hữu X thay đổi cùng nhau | Nhiều nơi bên ngoài cần sửa dù trách nhiệm X không thuộc về chúng |
| Test một quyết định cần gì? | Đưa input vào ranh giới và kiểm tra kết quả rõ ràng | Phải thiết lập hàng loạt dependency không thuộc quyết định đang test |
| Có thể hiểu giao diện không? | API nói ý định, giấu chi tiết triển khai | Người dùng API phải biết dữ liệu nội bộ, thứ tự gọi hoặc cờ ẩn |

Mục tiêu thực tế là **gắn kết đủ cao và phụ thuộc có lý do**. Coupling bằng không là bất khả thi trong một luồng có phối hợp; chia nhỏ quá mức có thể tạo quá nhiều lời gọi và trạng thái truyền qua các lớp. Hãy đánh giá **loại phụ thuộc**: phụ thuộc vào hợp đồng ổn định thường khác với phụ thuộc vào cấu trúc dữ liệu hoặc triển khai dễ đổi.

### 6.1. Nguyên tắc “những thứ thay đổi cùng nhau nên ở gần nhau”

Nếu hai đoạn cùng mô tả **một quy tắc nghiệp vụ**, thay đổi quy tắc thường cần cập nhật cả hai: nên cân nhắc một nơi sở hữu chung. Nhưng nếu hai đoạn chỉ **tình cờ trùng cú pháp** trong hai nghiệp vụ có lịch thay đổi khác nhau, gom chúng lại có thể tạo phụ thuộc sai.

Ví dụ, hai chương trình có thể cùng nhân 10% hôm nay: một bên là ưu đãi thành viên, bên kia là phí dịch vụ do hợp đồng riêng quy định. Nếu gộp chỉ vì phép nhân giống nhau, mỗi thay đổi độc lập về sau lại phải thêm điều kiện hoặc tranh luận với module còn lại. **Nguồn sự thật chung phải dựa trên cùng ý nghĩa nghiệp vụ**, không dựa trên số dòng giống nhau.

### 6.2. Các chỉ số chỉ là đầu mối điều tra

Số dòng, số method của lớp, số dependency, fan-in/fan-out, cyclomatic complexity, mức trùng lặp hay số file cùng đổi trong lịch sử commit đều có thể giúp tìm vùng mã cần xem. Chúng **không tự chứng minh** trách nhiệm bị đặt sai:

- Một lớp nhiều method nhưng tất cả cùng bảo vệ vòng đời của một thực thể có thể gắn kết tốt.
- Một hàm ít nhánh nhưng đọc dữ liệu từ năm hệ thống và thay đổi trạng thái ẩn có thể khó kiểm thử.
- Hai file thường xuất hiện trong cùng commit có thể chỉ do PR gom nhiều công việc, không nhất thiết vì chúng phụ thuộc sai.

Kết luận nên dựa vào **ngữ cảnh thay đổi cụ thể, hợp đồng hành vi, test và lịch sử sửa đổi có giải thích**, thay vì đặt một ngưỡng số học rồi refactor toàn bộ nơi vượt ngưỡng.

## 7. Từ ranh giới trách nhiệm đến các code smell

Code smell không phải bug hay kết luận thiết kế. Mỗi smell đưa ra một **giả thuyết** về trách nhiệm cần kiểm chứng.

| Smell | Liên hệ với trách nhiệm | Câu hỏi cần điều tra |
| --- | --- | --- |
| **Long Method** | Một hàm có thể chứa nhiều mức trừu tượng hoặc nhiều quyết định độc lập | Các bước có phục vụ cùng một mục tiêu? Có thể đặt tên cho từng phần mà không làm mất mạch đọc? |
| **Large Class** | Một lớp có thể chứa nhiều nhóm trạng thái/hành vi với lý do thay đổi khác nhau | Những nhóm method nào thường đổi cùng nhau? Bất biến nào thực sự cần được giữ chung? |
| **Duplicate Code** | Một quy tắc có thể đang bị nhiều thành phần cùng sở hữu | Những đoạn giống nhau có thật sự là cùng một chính sách, hay chỉ trùng hình thức? |
| **Feature Envy** | Hành vi có thể nằm xa nơi sở hữu dữ liệu/bất biến mà nó sử dụng | Logic có đang đào sâu vào dữ liệu đối tượng khác? Chuyển hành vi sang đó có giảm hiểu biết về nội bộ không? |
| **Shotgun Surgery** | Một quyết định có thể bị rải qua nhiều mô-đun | Với một yêu cầu nghiệp vụ cụ thể, vì sao phải sửa nhiều nơi? Có thể tập trung nguồn quyết định mà vẫn giữ ranh giới tích hợp hợp lý không? |

Hai smell có thể cùng chỉ về một vấn đề. Khi cùng chính sách giá được sao chép ở checkout, hóa đơn và báo cáo, mã có **Duplicate Code**; thay đổi chính sách gây **Shotgun Surgery** vì cần sửa đồng bộ nhiều file. Việc giải quyết nguồn sở hữu quy tắc có thể giảm cả hai. Ngược lại, **Feature Envy** đôi khi là dấu hiệu của phương thức đặt sai chỗ, nhưng một use case điều phối nhiều đối tượng vốn có lý do hợp lệ để gọi chúng.

### 7.1. Ví dụ phân biệt “nơi điều phối” và “nơi quyết định”

Giả sử **PlaceOrder** gọi **quotePrice**, **OrderRepository.save** và **ReceiptSender.send**. Đây là sự phối hợp hợp lý giữa các thành phần có trách nhiệm khác nhau. Nó chỉ trở thành vấn đề khi **PlaceOrder** bắt đầu tự truy cập sâu vào cấu trúc bảng giá để quyết định mức giảm hoặc tự xây dựng SQL và nội dung email theo từng nhà cung cấp.

Vì thế, cách đánh giá không phải “hàm này gọi nhiều đối tượng quá, hẳn là Feature Envy”, mà là “hàm này đang **sở hữu quyết định nào** và phải biết quá nhiều điều gì về đối tượng khác để thực hiện quyết định đó?”.

## 8. Kiểm chứng thiết kế bằng tình huống thay đổi

Một cách kiểm tra hữu ích là đặt **kịch bản thay đổi cụ thể** và quan sát phạm vi ảnh hưởng kỳ vọng. Giả sử ba yêu cầu dưới đây đến trong ba sprint khác nhau:

| Yêu cầu | Nơi dự kiến chịu trách nhiệm chính | Nếu phải sửa tràn sang nơi khác, nên xem gì? |
| --- | --- | --- |
| Gold tăng mức giảm từ 10% lên 12% | Chính sách giá (**Pricing**) | Có bản sao công thức ở invoice, checkout hoặc báo cáo không? |
| Đổi mẫu email biên nhận và nhà cung cấp gửi thư | Phần hiển thị/gửi thông báo (**Notification adapter**) | Quy trình đặt hàng có biết HTML, giao thức SMTP hoặc API provider không? |
| Chỉ lưu đơn sau khi xác nhận tồn kho | Điều phối luồng đặt hàng (**Ordering**) và hợp đồng tồn kho | Phần tính giá có vô tình phụ thuộc vào database hoặc quy tắc gửi mail không? |

Nếu ranh giới rõ, **không nhất thiết mỗi yêu cầu chỉ sửa đúng một file**. Một thay đổi có thể cần thêm migration, test, contract và cấu hình. Điều cần tìm là **trách nhiệm ra quyết định nằm ở một nơi phù hợp**, còn các thay đổi phụ trợ có nguyên nhân rõ ràng.

### 8.1. Thu thập bằng chứng

Khi nghi một lớp hoặc mô-đun ôm đồm, hãy:

1. **Đọc yêu cầu thật**: xác định ai quyết định thay đổi và hành vi nào bắt buộc giữ nguyên.
2. **Theo dấu hành vi**: tìm nơi ra quyết định, nơi chứa dữ liệu và các lời gọi xuyên ranh giới.
3. **Xem lịch sử thay đổi**: những file nào thường cùng đổi bởi **cùng một lý do**, có lần sửa thiếu hoặc gây lỗi hồi quy không?
4. **Kiểm tra test**: có cách test riêng quy tắc giá mà không phải khởi tạo database và hệ thống gửi mail không? Có test tích hợp bảo vệ toàn luồng không?
5. **Ước lượng công sửa và kiểm chứng**: trừu tượng mới có giúp các lần thay đổi dự kiến rẻ hơn và an toàn hơn không?

Không nên tính riêng “số file phải sửa” thành một chỉ tiêu tuyệt đối. Một thay đổi API công khai bắt buộc cập nhật nhiều consumer có thể là công việc hợp lệ; một dòng sửa không được test đầy đủ có thể rủi ro hơn.

### 8.2. Dùng test để bảo vệ ranh giới hành vi

Với phần tính giá thuần túy, có thể viết unit test rất gần với yêu cầu:

~~~ts
import assert from "node:assert/strict";

const quote = quotePrice({
  customerTier: "gold",
  items: [{ unitPriceCents: 2_500, quantity: 2 }]
});

assert.deepEqual(quote, {
  subtotalCents: 5_000,
  discountCents: 500,
  payableCents: 4_500
});
~~~

Test này chứng minh một trường hợp tính giá theo mức 10% hiện tại, **không chứng minh toàn bộ hệ thống đúng**. Cần bổ sung trường hợp regular, làm tròn, giỏ hàng rỗng nếu được cho phép, dữ liệu biên và kiểm tra luồng đặt hàng. Đối với **PlaceOrder**, dùng repository và sender giả để xác nhận số tiền đã truyền, thứ tự các bước và xử lý lỗi; tiếp tục có integration test cho adapter thật.

Khi làm refactoring, **giữ kỳ vọng hành vi hiện tại** trong test. Việc đổi mức giảm từ 10% lên 12% là thay đổi nghiệp vụ cần test mới; không nên trộn thay đổi đó vào cùng bước di chuyển trách nhiệm rồi gọi tất cả là refactoring.

## 9. Chọn kỹ thuật refactoring theo nơi đặt sai trách nhiệm

Từ dấu hiệu quan sát được, cần xác minh loại sai lệch rồi mới chọn kỹ thuật.

| Vấn đề được kiểm chứng | Refactoring có thể cân nhắc | Điều cần tránh |
| --- | --- | --- |
| Hàm chứa các bước rõ nghĩa ở nhiều mức trừu tượng | **Extract Method/Function**, đổi tên, chia hàm theo bước nghiệp vụ | Tạo hàng chục hàm một dòng khiến luồng khó theo dõi hơn |
| Một lớp chứa hai nhóm trạng thái/hành vi thay đổi độc lập | **Extract Class**, **Move Method/Field**, giữ bất biến ở đúng đối tượng | Chia lớp chỉ theo số lượng method, làm dữ liệu và hành vi xa nhau |
| Hành vi phụ thuộc sâu vào dữ liệu đối tượng khác | **Move Method** hoặc thêm hành vi mang ý nghĩa vào đối tượng sở hữu dữ liệu | Tạo vòng phụ thuộc hoặc đưa quy trình liên đối tượng vào một entity quá tải |
| Cùng chính sách được sao chép nhiều nơi | **Extract Function/Module**, đóng gói policy dùng chung | Gộp các quy tắc chỉ trùng cú pháp nhưng sẽ đổi độc lập |
| Thay một quyết định phải sửa rải rác nhiều mô-đun | **Encapsulate**, tập trung nguồn quyết định, giới thiệu API thích hợp | Dồn mọi thứ vào một module “shared” không có trách nhiệm rõ |
| Lớp nghiệp vụ biết quá nhiều về database, HTTP, email | Tách **interface/port** và phần triển khai adapter khi sự phụ thuộc cần được cô lập | Tạo lớp/interface trung gian vô ích khi chưa có lý do thay đổi |

Một quy trình nhỏ và an toàn:

1. **Nêu giả thuyết:** “Quy tắc giảm giá bị sao chép khiến mỗi lần đổi mức giảm phải sửa ba nơi”.
2. **Chốt hành vi cần giữ:** xác định tiền trả cho từng loại khách, chính sách làm tròn, lỗi và side effect.
3. **Bổ sung characterization test khi cần:** bảo vệ hành vi đang chạy, kể cả hành vi chưa được ghi rõ trong tài liệu.
4. **Di chuyển từng trách nhiệm:** trích hàm hoặc module tính giá, chuyển các nơi sử dụng sang giao diện chung.
5. **Chạy test và đọc lại quan hệ phụ thuộc:** kiểm tra logic vẫn đúng và nguồn quyết định thực sự được tập trung.
6. **Theo dõi lần thay đổi sau:** so sánh phạm vi sửa, thời gian tìm hiểu, review và lỗi hồi quy; điều chỉnh thiết kế nếu lợi ích không xuất hiện.

Chi phí tạo thêm ranh giới cũng có thật: nhiều file hơn, tên gọi mới, số lần chuyển hướng khi đọc và hợp đồng giữa các thành phần. Vì vậy, **không phải mọi smell đều đáng sửa ngay**. Nếu khu vực mã ổn định, rủi ro refactoring lớn hoặc test chưa đủ, bước phù hợp trước tiên có thể là quan sát thêm hoặc xây test bảo vệ.

## 10. Những cách hiểu sai thường gặp

**“SRP nghĩa là mỗi hàm chỉ được có một dòng hoặc mỗi class chỉ có một method.”** Không đúng. Hàm và lớp có thể thực hiện nhiều bước, miễn những bước đó hợp thành một trách nhiệm có ý nghĩa và không trộn các lý do thay đổi độc lập.

**“Tách càng nhiều mô-đun càng ít coupling.”** Không chắc. Quá nhiều lớp chuyển tiếp, interface và lời gọi xuyên ranh giới có thể tăng coupling về quy trình hoặc làm hành vi bị phân tán. Ít phụ thuộc vào chi tiết dễ đổi mới là lợi ích cần tìm.

**“Tất cả code lặp phải được dùng chung.”** Chưa chắc. Nếu hai miền nghiệp vụ chỉ tình cờ giống nhau, gộp sẽ khiến thay đổi độc lập trở nên khó khăn. Hãy hỏi xem chúng có cùng một nguồn sự thật về chính sách hay không.

**“Có một lớp use case gọi nhiều đối tượng tức là Feature Envy.”** Không nhất thiết. Điều phối các đối tượng có thể là trách nhiệm chính của use case. Nghi vấn phát sinh khi nó tự quyết định nội quy hoặc truy cập sâu dữ liệu mà thành phần khác nên sở hữu.

**“Hết Long Method và Large Class thì thiết kế chắc chắn tốt.”** Không. Các hàm ngắn vẫn có thể gây Shotgun Surgery nếu quy tắc trải khắp nơi, hoặc khó kiểm thử nếu phụ thuộc ngầm. Cần kiểm chứng bằng thay đổi thật.

**“Cứ chuyển hết nghiệp vụ vào entity.”** Không hợp lý trong mọi trường hợp. Quy tắc thuộc một thực thể và bất biến của nó có thể nên đặt tại entity; quy trình phối hợp nhiều hệ thống thường phù hợp hơn ở application service/use case. Lựa chọn phải dựa vào quyền sở hữu quyết định và nhu cầu thay đổi.

## 11. Bài tập phân tích: bạn sẽ đặt trách nhiệm ở đâu?

Một ứng dụng giao hàng có những yêu cầu sau:

1. Đơn từ 500.000 đồng được miễn phí vận chuyển.
2. Khi khách xác nhận đơn, hệ thống kiểm tra địa chỉ, lưu đơn và gửi thông báo.
3. Khi chuyển nhà cung cấp vận chuyển, định dạng request và cơ chế xác thực API thay đổi.
4. Báo cáo cuối ngày phải hiển thị đúng tổng phí vận chuyển được áp dụng cho từng đơn.

Hãy tự trả lời:

- **Ai sở hữu quy tắc miễn phí vận chuyển?** Quy tắc nên có một nơi chịu trách nhiệm; báo cáo có thể dùng kết quả đã ghi nhận hoặc cùng chính sách tùy hợp đồng nghiệp vụ, tránh tự sao chép công thức nếu nó thực sự dùng chung.
- **Ai sở hữu trình tự kiểm tra, lưu và thông báo?** Một use case điều phối thường phù hợp, với hợp đồng rõ cho các thao tác bên ngoài.
- **Ai sở hữu giao thức API của nhà vận chuyển?** Adapter tích hợp; việc đổi token, endpoint hoặc cách tạo request thường không nên làm thay đổi công thức miễn phí vận chuyển.
- **Nếu sửa ngưỡng miễn phí vận chuyển phải chỉnh bốn file, đây là smell gì?** Có thể là Duplicate Code và Shotgun Surgery, nhưng cần kiểm tra bốn thay đổi có cùng một lý do hay bao gồm cập nhật test, cấu hình và tài liệu hợp lệ.

Có thể dùng mẫu sau trong code review để ghi nhận quyết định:

| Điểm cần ghi | Câu trả lời minh họa |
| --- | --- |
| Trách nhiệm đang xem xét | Tính phí vận chuyển của đơn |
| Chủ thể/lý do thay đổi | Chính sách miễn phí vận chuyển thay đổi |
| Nơi sở hữu đề xuất | Mô-đun shipping-pricing |
| Nơi chỉ sử dụng kết quả | Luồng xác nhận đơn và báo cáo |
| Bằng chứng nghi ngờ có vấn đề | Cùng công thức đang nằm ở checkout và báo cáo |
| Cách kiểm chứng | Xem yêu cầu, lịch sử PR, test các ngưỡng 499.999 và 500.000 đồng |
| Refactoring ứng viên | Tách nguồn quy tắc chung và giữ API tính phí rõ ràng |
| Điều kiện dừng | Hành vi giữ nguyên, không tạo dependency vòng, lần sửa tiếp theo có ranh giới rõ |

Mẫu này không phải biểu mẫu bắt buộc cho mọi hàm. Nó hữu ích khi nhóm cần quyết định liệu một đoạn mã đáng nghi có thật sự chứa sai lệch về trách nhiệm và chi phí sửa chữa có tương xứng với lợi ích không.

## 12. Tổng kết

**Hàm** nên diễn đạt một công việc mạch lạc với hợp đồng rõ. **Lớp** nên sở hữu các hành vi và bất biến gắn kết. **Mô-đun** nên đóng gói một nhóm quyết định liên quan và cung cấp ranh giới phụ thuộc phù hợp. Ba cấp này bổ trợ nhau: hàm rõ ràng chưa đủ nếu lớp ôm nhiều lý do thay đổi; lớp gọn chưa đủ nếu một quy tắc lại phân tán trên nhiều mô-đun.

Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery giúp phát hiện **nghi vấn về nơi đặt trách nhiệm**. Để kết luận, hãy đặt câu hỏi về lý do thay đổi, quan sát phạm vi ảnh hưởng, đọc lịch sử công việc và dùng test kiểm chứng hành vi. Refactoring có giá trị khi nó làm rõ nơi sở hữu quyết định, giảm phụ thuộc không cần thiết và khiến những thay đổi thực tế dễ hiểu, dễ kiểm thử và an toàn hơn.
