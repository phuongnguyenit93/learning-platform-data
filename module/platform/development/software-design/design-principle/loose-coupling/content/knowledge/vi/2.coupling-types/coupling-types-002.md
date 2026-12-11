# Liên kết qua dữ liệu toàn cục và tài nguyên dùng chung

Trong một hệ thống, nhiều thành phần thường cần đọc hoặc cập nhật cùng một trạng thái: thông tin người dùng hiện tại, tồn kho, cấu hình, dữ liệu đơn hàng, bộ nhớ đệm hoặc một tệp dùng chung. Chia sẻ dữ liệu có thể thuận tiện, nhưng nếu các thành phần truy cập trực tiếp vào cùng một vùng dữ liệu hoặc cùng phụ thuộc vào cách một tài nguyên được tổ chức, thay đổi ở một nơi dễ lan sang nhiều nơi khác.

Bài học này tập trung vào hai tình huống thường gặp:

- **Liên kết qua dữ liệu toàn cục (common coupling):** nhiều thành phần cùng đọc hoặc sửa một vùng dữ liệu có phạm vi toàn cục, chẳng hạn biến toàn cục, singleton có trạng thái hoặc đối tượng dùng chung trong bộ nhớ.
- **Liên kết qua tài nguyên dùng chung:** nhiều thành phần cùng phụ thuộc vào một tài nguyên bên ngoài như cơ sở dữ liệu, bảng dữ liệu, tệp, cache, hàng đợi hoặc giao thức. Tùy cách phụ thuộc, trường hợp này có thể mang đặc điểm của common coupling hoặc external coupling.

Mục tiêu không phải loại bỏ mọi hình thức chia sẻ. Mục tiêu là làm rõ ai sở hữu trạng thái, ai được phép thay đổi nó và các thành phần cộng tác với nhau qua hợp đồng ổn định nào.

## 1. Nhận diện hai dạng liên kết

### 1.1. Dữ liệu toàn cục và common coupling

Một dữ liệu được xem là toàn cục khi nhiều thành phần có thể truy cập nó mà không cần nhận nó như một phụ thuộc tường minh. Ví dụ:

- Biến ở phạm vi module được xuất ra để nhiều module import.
- Một singleton lưu trạng thái có thể thay đổi trong suốt vòng đời ứng dụng.
- Một đối tượng `AppState` hoặc `GlobalContext` chứa nhiều loại dữ liệu nghiệp vụ.
- Một biến tĩnh được dùng làm nơi lưu dữ liệu chung.

Khi các thành phần cùng phụ thuộc vào cấu trúc bên trong của vùng dữ liệu đó, chúng có **common coupling**. Chỉ cần đổi tên trường, kiểu dữ liệu, quy tắc cập nhật hoặc thời điểm khởi tạo, nhiều thành phần có thể phải thay đổi theo.

Ví dụ, module đặt hàng và module báo cáo cùng đọc trực tiếp `globalState.orders`. Module đặt hàng ghi đơn hàng theo một cấu trúc; module báo cáo giả định cấu trúc đó luôn tồn tại và có một số trường nhất định. Mối quan hệ giữa hai module không được thể hiện qua API nghiệp vụ mà ẩn trong cách chúng sử dụng chung một biến.

### 1.2. Tài nguyên dùng chung

Tài nguyên dùng chung có thể nằm ngoài tiến trình ứng dụng hoặc được nhiều tiến trình cùng truy cập:

- Nhiều dịch vụ đọc và ghi trực tiếp cùng các bảng trong một cơ sở dữ liệu.
- Nhiều thành phần cùng ghi vào một tệp hoặc cùng dựa vào định dạng tệp.
- Nhiều dịch vụ dùng chung cache và tự thỏa thuận quy tắc đặt khóa, thời hạn và cách vô hiệu hóa dữ liệu.
- Nhiều thành phần gửi và nhận thông điệp qua cùng một hàng đợi hoặc dựa vào cùng một cấu trúc thông điệp.

Việc cùng sử dụng một cơ sở dữ liệu hay một message broker không tự động tạo ra thiết kế tồi. Rủi ro tăng lên khi các thành phần phụ thuộc trực tiếp vào chi tiết nội bộ của tài nguyên, tự cập nhật cùng dữ liệu mà không có quy tắc sở hữu rõ ràng, hoặc ngầm giả định về thứ tự và thời điểm thao tác.

Ví dụ, dịch vụ Đơn hàng và dịch vụ Kho cùng cập nhật bảng `products`. Dịch vụ Đơn hàng tự trừ `stock_quantity`; dịch vụ Kho cũng tự trừ trường đó khi xử lý yêu cầu giữ hàng. Cả hai đang cùng thực thi quy tắc tồn kho và có thể ghi đè kết quả của nhau.

### 1.3. Phân biệt với các dạng liên kết khác

| Dạng liên kết | Điều các thành phần phụ thuộc vào | Ví dụ |
|---|---|---|
| Liên kết dữ liệu (data coupling) | Dữ liệu cần thiết được truyền qua tham số hoặc hợp đồng rõ ràng | Hàm nhận `orderId` và `quantity` |
| Liên kết điều khiển (control coupling) | Cờ hoặc mã điều khiển quyết định luồng xử lý bên trong thành phần khác | Gọi hàm với `mode = 3` để chọn nhánh xử lý |
| Liên kết chung (common coupling) | Một vùng dữ liệu chung có thể được nhiều thành phần truy cập | Nhiều module cùng sửa `globalState` |
| Liên kết bên ngoài (external coupling) | Định dạng, giao thức hoặc quy ước bên ngoài được nhiều thành phần cùng tuân theo | Nhiều dịch vụ phụ thuộc vào cấu trúc CSV hoặc schema thông điệp |

Một tình huống có thể mang nhiều đặc điểm cùng lúc. Chẳng hạn, nhiều dịch vụ cùng sửa một bảng dữ liệu là chia sẻ trạng thái; nếu chúng còn phụ thuộc trực tiếp vào tên cột và cấu trúc bảng, chúng cũng đang phụ thuộc vào một hợp đồng dữ liệu bên ngoài. Điều cần đánh giá là mức độ phụ thuộc thực tế và phạm vi thay đổi mà nó gây ra.

## 2. Ví dụ: trạng thái toàn cục làm lộ chi tiết nội bộ

Giả sử một ứng dụng bán hàng dùng đối tượng toàn cục để lưu người dùng hiện tại và tồn kho:

```ts
// global-state.ts
export const globalState = {
  currentUserId: "",
  stockBySku: new Map<string, number>(),
};
```

Module đặt hàng truy cập trực tiếp vào đối tượng này:

```ts
// place-order.ts
import { globalState } from "./global-state";

export function placeOrder(sku: string, quantity: number) {
  if (!globalState.currentUserId) {
    throw new Error("User is not signed in");
  }

  const available = globalState.stockBySku.get(sku) ?? 0;
  if (available < quantity) {
    throw new Error("Insufficient stock");
  }

  globalState.stockBySku.set(sku, available - quantity);

  return {
    userId: globalState.currentUserId,
    sku,
    quantity,
  };
}
```

Đoạn mã ngắn, nhưng module đặt hàng đang phụ thuộc vào nhiều chi tiết:

1. Ứng dụng lưu người dùng hiện tại trong `globalState.currentUserId`.
2. Tồn kho được biểu diễn bằng `Map<string, number>`.
3. Quy tắc giảm tồn kho được thực hiện ngay tại nơi đặt hàng.
4. Trạng thái đã được khởi tạo và có thể truy cập vào đúng thời điểm hàm chạy.

Nếu sau này trạng thái người dùng được quản lý theo từng phiên, tồn kho chuyển sang cơ sở dữ liệu, hoặc ứng dụng xử lý nhiều yêu cầu đồng thời, module đặt hàng phải biết về các thay đổi đó. Một thay đổi trong cách lưu trữ có thể kéo theo thay đổi ở tất cả nơi đang truy cập trực tiếp.

Dữ liệu toàn cục có trạng thái còn làm cho kết quả kiểm thử phụ thuộc vào thứ tự chạy. Một bài kiểm thử thay đổi `stockBySku` có thể khiến bài kiểm thử tiếp theo thất bại nếu trạng thái không được khôi phục. Trong môi trường chạy đồng thời, thao tác đọc rồi ghi riêng rẽ cũng có thể gây mất cập nhật: hai yêu cầu cùng đọc một số lượng tồn kho, cùng tính toán trên giá trị cũ rồi ghi kết quả, khiến một lần giữ hàng không được phản ánh.

## 3. Vì sao tài nguyên dùng chung làm thay đổi lan rộng?

### 3.1. Phụ thuộc vào cấu trúc lưu trữ

Khi nhiều thành phần tự viết truy vấn SQL trên cùng các bảng, schema cơ sở dữ liệu trở thành hợp đồng ngầm giữa chúng. Đổi tên cột, tách bảng hoặc thay đổi ý nghĩa của một trường có thể làm hỏng nhiều dịch vụ.

Tương tự, khi nhiều thành phần tự tạo và đọc cache key như `product:{id}:stock`, việc đổi quy tắc đặt khóa hoặc thời hạn cache đòi hỏi tất cả bên liên quan phải thay đổi đồng bộ.

### 3.2. Tranh chấp quyền cập nhật

Nếu nhiều thành phần cùng sửa một dữ liệu, cần xác định:

- Thành phần nào chịu trách nhiệm duy trì quy tắc nghiệp vụ?
- Thao tác nào phải nguyên tử?
- Điều gì xảy ra khi hai yêu cầu cập nhật cùng lúc?
- Có thể đọc dữ liệu cũ trong bao lâu?
- Ai xử lý lỗi một phần hoặc thao tác thử lại?

Không trả lời rõ các câu hỏi này dễ dẫn đến dữ liệu không nhất quán, ghi đè lẫn nhau hoặc lỗi chỉ xuất hiện khi tải cao.

### 3.3. Phụ thuộc vào vòng đời và thứ tự

Một thành phần có thể giả định cache đã được nạp, tệp cấu hình đã tồn tại, kết nối đã mở hoặc một dịch vụ khác đã ghi dữ liệu trước đó. Đây là dạng phụ thuộc theo thời điểm: thứ tự khởi động và thứ tự gọi trở thành một phần của hợp đồng dù không được khai báo rõ.

### 3.4. Khó kiểm thử độc lập

Một module đọc biến toàn cục hoặc kết nối trực tiếp đến tài nguyên thật thường khó kiểm thử riêng. Kiểm thử có thể cần khởi tạo cả ứng dụng, phụ thuộc dữ liệu của môi trường hoặc phải dọn trạng thái sau mỗi lần chạy. Khi nhiều kiểm thử dùng chung một tài nguyên có thể thay đổi, chúng còn có nguy cơ ảnh hưởng lẫn nhau.

## 4. Cách giảm liên kết mà vẫn chia sẻ tài nguyên hợp lý

### 4.1. Đóng gói trạng thái sau một ranh giới sở hữu

Chọn một thành phần chịu trách nhiệm duy trì dữ liệu và các quy tắc liên quan. Thành phần khác yêu cầu thao tác qua API thay vì truy cập cấu trúc nội bộ.

Ví dụ, thay vì để mọi module sửa `stockBySku`, chỉ thành phần quản lý kho cung cấp các thao tác như `reserveStock`, `releaseStock` và `getAvailableStock`. Thành phần sở hữu có thể thay đổi cách lưu trữ mà không buộc bên gọi biết chi tiết đó.

Đóng gói có ý nghĩa khi nó bảo vệ được bất biến nghiệp vụ. Chỉ chuyển biến toàn cục vào một class nhưng vẫn cung cấp getter/setter cho mọi trường thì chưa tạo ra ranh giới sở hữu thực sự.

### 4.2. Dùng Dependency Inversion và hợp đồng nhỏ

Module nghiệp vụ nên phụ thuộc vào một abstraction mô tả điều nó cần, thay vì phụ thuộc trực tiếp vào một cơ sở dữ liệu, singleton hoặc thư viện hạ tầng cụ thể.

Ví dụ:

```ts
export interface Inventory {
  reserve(input: {
    sku: string;
    quantity: number;
  }): Promise<void>;
}

export interface OrderRepository {
  save(order: {
    userId: string;
    sku: string;
    quantity: number;
  }): Promise<void>;
}

export class PlaceOrder {
  constructor(
    private readonly inventory: Inventory,
    private readonly orders: OrderRepository,
  ) {}

  async execute(input: {
    userId: string;
    sku: string;
    quantity: number;
  }): Promise<void> {
    await this.inventory.reserve({
      sku: input.sku,
      quantity: input.quantity,
    });

    await this.orders.save(input);
  }
}
```

`PlaceOrder` chỉ biết hợp đồng `Inventory` và `OrderRepository`. Nó không biết tồn kho nằm trong `Map`, bảng SQL hay một dịch vụ từ xa. Thông tin người dùng cũng được truyền tường minh trong đầu vào thay vì đọc từ biến toàn cục.

Các adapter triển khai hợp đồng có thể dùng chung connection pool hoặc client hạ tầng:

```ts
const placeOrder = new PlaceOrder(
  new SqlInventory(databasePool),
  new SqlOrderRepository(databasePool),
);
```

Điểm quan trọng là nơi lắp ghép phụ thuộc quyết định cách tạo và chia sẻ tài nguyên. Module nghiệp vụ không tự tìm một singleton toàn cục hoặc tự tạo kết nối ngầm. Việc dùng chung `databasePool` vẫn có thể hợp lý vì vòng đời của nó được quản lý tập trung và chi tiết truy cập dữ liệu nằm trong adapter.

Ví dụ trên minh họa hướng phụ thuộc; hai lời gọi `reserve` và `save` chưa tự động trở thành một giao dịch nguyên tử. Nếu cả hai thao tác dùng chung một cơ sở dữ liệu, có thể đặt chúng trong cùng transaction thông qua một abstraction quản lý đơn vị công việc. Nếu chúng thuộc các dịch vụ hoặc tài nguyên độc lập, cần thiết kế quy trình nhất quán phù hợp, chẳng hạn saga với thao tác bù để giải phóng lượng hàng đã giữ khi lưu đơn thất bại, kết hợp idempotency khi thử lại. Một transaction cục bộ không thể tự bảo đảm tính nguyên tử xuyên nhiều dịch vụ.

### 4.3. Xác định chủ sở hữu của tài nguyên

Với cơ sở dữ liệu, cache, tệp hoặc hàng đợi, hãy thống nhất một nơi chịu trách nhiệm về quy tắc ghi và vòng đời. Một số cách thường dùng:

- Một dịch vụ sở hữu dữ liệu nghiệp vụ và cung cấp API cho dịch vụ khác.
- Một repository hoặc adapter che giấu truy vấn và schema khỏi tầng nghiệp vụ.
- Một thành phần chuyên trách đọc/ghi tệp và xác thực định dạng.
- Một adapter quản lý cache key, thời hạn và quy tắc vô hiệu hóa.
- Một publisher/consumer sở hữu hợp đồng thông điệp và phiên bản schema.

Nếu nhiều dịch vụ cần truy cập cùng một cơ sở dữ liệu vì yêu cầu vận hành, hãy giới hạn phần schema mà mỗi dịch vụ được phép ghi. Quyền đọc chung có thể chấp nhận được trong một số kiến trúc; quyền ghi chồng lấn vào cùng dữ liệu nghiệp vụ cần được thiết kế cẩn thận.

### 4.4. Làm rõ quy tắc đồng thời và nhất quán

Đóng gói và abstraction không tự giải quyết tranh chấp cập nhật. Tài nguyên có ghi đồng thời cần cơ chế phù hợp với yêu cầu nghiệp vụ, ví dụ:

- Transaction để nhóm các thay đổi phải thành công hoặc thất bại cùng nhau.
- Cập nhật nguyên tử hoặc khóa phù hợp khi nhiều yêu cầu cùng sửa một bản ghi.
- Optimistic locking với phiên bản dữ liệu để phát hiện cập nhật dựa trên dữ liệu cũ.
- Idempotency key để thao tác thử lại không tạo ra kết quả trùng lặp.
- Quy tắc hết hạn và vô hiệu hóa cache rõ ràng.
- Schema có phiên bản và quy trình tương thích khi thay đổi thông điệp hoặc tệp.

Không nên thêm cơ chế phức tạp một cách máy móc. Hãy chọn dựa trên bất biến cần bảo vệ, mức độ đồng thời và yêu cầu nhất quán của hệ thống.

### 4.5. Chia sẻ dữ liệu bất biến khi có thể

Dữ liệu cấu hình chỉ đọc, được xác thực và không thay đổi trong vòng đời phù hợp, thường ít rủi ro hơn trạng thái có thể bị nhiều thành phần sửa. Nếu cần chia sẻ dữ liệu, ưu tiên snapshot bất biến hoặc bản sao chỉ đọc qua API. Với dữ liệu có thể thay đổi, cung cấp thao tác nghiệp vụ rõ ràng thay vì cho phép mọi nơi cập nhật tùy ý.

## 5. Kiểm thử tại ranh giới cộng tác

Một ranh giới tốt giúp kiểm thử hành vi của module mà không cần khởi động toàn bộ hạ tầng.

### 5.1. Unit test với dependency giả

Có thể thay `Inventory` bằng một fake nhỏ để kiểm tra module đặt hàng:

```ts
const calls: Array<{ sku: string; quantity: number }> = [];

const fakeInventory: Inventory = {
  async reserve(input) {
    calls.push(input);
  },
};

const savedOrders: Array<{
  userId: string;
  sku: string;
  quantity: number;
}> = [];

const fakeOrders: OrderRepository = {
  async save(order) {
    savedOrders.push(order);
  },
};

const useCase = new PlaceOrder(fakeInventory, fakeOrders);

await useCase.execute({
  userId: "user-17",
  sku: "BOOK-01",
  quantity: 2,
});

if (calls.length !== 1 || savedOrders.length !== 1) {
  throw new Error("Unexpected order workflow");
}
```

Bài kiểm thử này xác nhận luồng nghiệp vụ gọi đúng các cộng tác viên. Nó không chứng minh truy vấn SQL hoặc transaction hoạt động đúng; đó là trách nhiệm của kiểm thử adapter và tích hợp.

### 5.2. Contract test và integration test

- **Contract test:** xác minh adapter tuân thủ hợp đồng mà module nghiệp vụ mong đợi, ví dụ `reserve` từ chối khi không đủ tồn kho.
- **Integration test:** chạy với cơ sở dữ liệu, cache hoặc broker thật (thường trong môi trường kiểm thử) để xác minh truy vấn, transaction, schema và cấu hình kết nối.
- **Kiểm thử đồng thời:** khi nghiệp vụ có cập nhật cạnh tranh, xác minh hai yêu cầu đồng thời không phá vỡ bất biến như tồn kho không âm.
- **Kiểm thử tương thích:** khi thay đổi schema hoặc định dạng thông điệp, xác minh các bên tiêu thụ vẫn xử lý được dữ liệu theo phiên bản đã cam kết.

Fake giúp kiểm thử nhanh và cô lập; kiểm thử tích hợp xác nhận adapter hoạt động với tài nguyên thật. Hai loại kiểm thử bổ sung cho nhau.

## 6. Quy trình refactor một vùng dữ liệu dùng chung

Khi gặp một biến toàn cục hoặc tài nguyên bị nhiều module truy cập, có thể thực hiện theo trình tự sau:

1. **Tìm các bên sử dụng:** xác định module nào đọc, module nào ghi, dữ liệu nào là trạng thái nghiệp vụ và những giả định về vòng đời.
2. **Xác định chủ sở hữu:** chọn thành phần chịu trách nhiệm bảo vệ bất biến và quyết định thao tác hợp lệ.
3. **Định nghĩa hợp đồng tối thiểu:** mô tả các thao tác mà bên gọi thực sự cần. Tránh phơi bày toàn bộ cấu trúc dữ liệu hoặc các phương thức hạ tầng.
4. **Đưa truy cập vào adapter:** gom logic đọc/ghi tài nguyên vào thành phần có trách nhiệm rõ ràng.
5. **Tiêm phụ thuộc:** tạo adapter ở composition root và truyền abstraction vào module nghiệp vụ.
6. **Chuyển từng bên gọi:** thay truy cập trực tiếp bằng lời gọi hợp đồng; loại bỏ đường truy cập cũ sau khi không còn người dùng.
7. **Bổ sung kiểm thử ranh giới:** kiểm thử hành vi bằng fake, sau đó kiểm tra adapter với tài nguyên thật và kiểm tra các tình huống đồng thời nếu cần.

Một sơ đồ phụ thuộc sau khi tách ranh giới có thể như sau:

```mermaid
flowchart TD
    A[Composition root] --> B[PlaceOrder]
    A --> C[SqlInventory adapter]
    A --> D[SqlOrderRepository adapter]
    B -->|Inventory contract| C
    B -->|OrderRepository contract| D
    C --> E[(Database)]
    D --> E
```

Module nghiệp vụ chỉ phụ thuộc vào hợp đồng. Adapter chịu trách nhiệm giao tiếp với tài nguyên cụ thể. Composition root chịu trách nhiệm tạo và kết nối các thành phần.

## 7. Khi nào chia sẻ là hợp lý?

Chia sẻ không phải lúc nào cũng cần loại bỏ. Một số trường hợp thường hợp lý:

- Cấu hình bất biến được nạp một lần và cung cấp dưới dạng chỉ đọc.
- Logger, metrics client hoặc connection pool có API ổn định và vòng đời được quản lý rõ ràng.
- Nhiều thành phần đọc cùng một nguồn dữ liệu, trong khi quyền cập nhật và quy tắc nghiệp vụ được kiểm soát.
- Một tài nguyên được chia sẻ vì giới hạn vận hành, nhưng việc truy cập đã được đóng gói sau adapter hoặc dịch vụ sở hữu.

Hãy xem xét mức độ rủi ro qua các câu hỏi: dữ liệu có thể thay đổi không, ai có quyền ghi, cấu trúc lưu trữ có bị lộ ra ngoài không, thay đổi có cần triển khai đồng thời nhiều thành phần không, và kiểm thử có thể thay tài nguyên thật bằng một phụ thuộc giả không?

Nếu trạng thái có thể thay đổi, nhiều nơi có quyền sửa và không có một hợp đồng sở hữu rõ ràng, liên kết thường sẽ tăng nhanh khi hệ thống phát triển.

## 8. Tự kiểm tra thiết kế

Trước khi chấp nhận một vùng dữ liệu hoặc tài nguyên dùng chung, hãy kiểm tra:

- [ ] Tôi có xác định được thành phần sở hữu dữ liệu và các bất biến của nó không?
- [ ] Bên sử dụng có truy cập trực tiếp cấu trúc nội bộ, biến toàn cục hoặc schema lưu trữ không?
- [ ] Các phụ thuộc quan trọng có được truyền tường minh qua constructor hoặc tham số không?
- [ ] Hợp đồng có mô tả thao tác nghiệp vụ cần thiết thay vì phơi bày chi tiết hạ tầng không?
- [ ] Quy tắc ghi đồng thời, thử lại, transaction và cache đã rõ ràng khi nghiệp vụ yêu cầu chưa?
- [ ] Tôi có thể kiểm thử module bằng fake mà không cần khởi động toàn bộ hệ thống không?
- [ ] Có kiểm thử tích hợp hoặc contract test cho adapter và tài nguyên thật không?

**Kết luận:** Dữ liệu toàn cục và tài nguyên dùng chung trở thành nguồn liên kết chặt khi nhiều thành phần phụ thuộc vào cùng trạng thái có thể thay đổi, cấu trúc lưu trữ hoặc quy tắc truy cập ngầm. Encapsulation giúp bảo vệ quyền sở hữu và bất biến; Dependency Inversion cùng dependency injection làm rõ hợp đồng cộng tác; kiểm thử ranh giới giúp xác minh từng phần độc lập. Nhờ đó, thay đổi cách triển khai một tài nguyên ít gây tác động dây chuyền đến các thành phần còn lại.

