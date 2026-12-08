# Tách lớp theo trách nhiệm có tính gắn kết

Một lớp có 1.000 dòng chưa chắc thiết kế kém hơn một lớp 100 dòng. Điều đáng quan tâm hơn là **những dữ liệu và hành vi bên trong có cùng phục vụ một mục đích rõ ràng không, và khi một quy tắc thay đổi thì bao nhiêu phần của lớp phải bị ảnh hưởng**. Một lớp cùng lúc tính giá, lưu cơ sở dữ liệu, gửi email và định dạng báo cáo thường có nhiều lý do thay đổi độc lập. Đây là tín hiệu cần điều tra của **Large Class** và độ gắn kết trách nhiệm thấp.

Bài học thuộc chương **Lớp quá lớn** trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu chung của module là nhận diện các code smell như **Long Method**, **Large Class**, **Duplicate Code**, **Feature Envy** và **Shotgun Surgery**, kiểm chứng bằng ngữ cảnh, test, chỉ số rồi chọn kỹ thuật refactoring phù hợp. Ở bài này, trọng tâm là **tách lớp theo trách nhiệm có tính gắn kết**: tìm những nhóm dữ liệu và hành vi thực sự thuộc về nhau, xác định ranh giới, sau đó chuyển chúng sang nơi sở hữu thích hợp mà vẫn bảo toàn hợp đồng bên ngoài.

## 1. Hiểu đúng tính gắn kết trong một lớp

**Cohesion (tính gắn kết)** mô tả mức độ các thành phần trong cùng một module/lớp phối hợp để phục vụ một mục đích thống nhất. Một lớp có tính gắn kết cao khi người đọc có thể giải thích rõ **lớp chịu trách nhiệm về điều gì**, các phương thức làm việc với những bất biến liên quan nhau và các thay đổi cùng loại tập trung vào lớp đó.

Ví dụ:

- \`OrderPricing\` tập trung các phép tính số tiền phải trả và chính sách giá hiện hành.
- \`ReceiptRepository\` đảm trách lưu và truy xuất biên nhận theo hợp đồng lưu trữ.
- \`ReceiptSender\` chịu trách nhiệm phát biên nhận đến người nhận qua một kênh.
- \`CheckoutService\` điều phối trình tự hoàn tất checkout dựa trên những khả năng bên trên.

Đó là những trách nhiệm khác nhau. Chúng **có thể cộng tác trong một use case** mà không cần sống chung một lớp.

### 1.1. Phân biệt cohesion và coupling

Hai khái niệm thường được xem xét cùng nhau:

| Khái niệm | Câu hỏi chính | Tín hiệu tốt |
| --- | --- | --- |
| **Cohesion — gắn kết nội bộ** | Thành phần bên trong một lớp có cùng phục vụ một khái niệm hoặc tập bất biến không? | Các phương thức chia sẻ những dữ liệu có ý nghĩa, có cùng lý do thay đổi |
| **Coupling — mức phụ thuộc** | Một lớp cần biết và phụ thuộc vào bao nhiêu chi tiết của lớp khác? | Phụ thuộc qua hợp đồng cần thiết, ít biết cấu trúc nội bộ, ít thay đổi dây chuyền |

Tách một lớp thành năm lớp **không tự động tăng chất lượng**. Nếu các lớp mới liên tục sửa trạng thái nội bộ của nhau, phải gọi theo thứ tự khó nhớ hoặc tạo vòng phụ thuộc, tổng mức kết dính giữa các lớp có thể tăng đến mức khó bảo trì hơn trước.

Tính gắn kết tốt cũng **không đồng nghĩa mọi phương thức phải dùng chung tất cả các trường**. Một lớp có thể quản lý một bất biến nghiệp vụ xuyên qua nhiều phương thức, dù mỗi phương thức chỉ đọc một phần dữ liệu. Ngược lại, nhiều phương thức cùng truy cập \`logger\`, \`config\` hoặc một đối tượng \`context\` khổng lồ chưa chắc có chung trách nhiệm.

### 1.2. Single Responsibility Principle: một lý do thay đổi có ý nghĩa

**Single Responsibility Principle (SRP)** thường được diễn giải là một module nên có một lý do thay đổi. Điều này **không phải** "một lớp chỉ được có một phương thức" hoặc "mỗi lớp chỉ quản lý một dòng code".

Ở cấp thiết kế, cần xác định **nhóm yêu cầu hoặc bên liên quan nào có quyền làm thay đổi lớp**. Ví dụ:

- Nhóm chính sách giá đổi mức giảm cho khách VIP;
- Nhóm dữ liệu đổi cấu trúc bảng biên nhận;
- Nhóm truyền thông đổi mẫu email;
- Nhóm sản phẩm đổi thứ tự bước checkout.

Nếu một lớp phải sửa vì cả bốn loại quyết định độc lập ấy, có cơ sở xem xét tách trách nhiệm. Nếu hai phương thức cùng phục vụ quy tắc giá và thường đổi cùng nhau, chỉ vì chúng dài hoặc nhiều dòng chưa phải lý do tốt để chia thành hai lớp.

## 2. Nhận diện các nhóm trách nhiệm trong một Large Class

Một Large Class thường bộc lộ qua **cụm dữ liệu và phương thức** có mức liên quan mạnh bên trong từng cụm nhưng liên quan yếu giữa các cụm.

Ví dụ một lớp giả định có các nhóm phương thức:

| Nhóm | Trường dữ liệu/phụ thuộc chủ yếu | Các phương thức | Lý do có thể thay đổi |
| --- | --- | --- | --- |
| **Tính giá** | Chính sách giá, danh sách sản phẩm, mức giảm | \`subtotal\`, \`calculateDiscount\`, \`payableCents\` | Thay quy tắc tính tiền |
| **Lưu trữ** | Database client, mapping cột, giao dịch | \`insertReceipt\`, \`findReceipt\`, \`mapDbRow\` | Đổi schema, SQL, chiến lược truy cập dữ liệu |
| **Gửi thông báo** | Mail client, template, địa chỉ người nhận | \`buildEmailBody\`, \`sendReceipt\` | Đổi nội dung/kênh gửi |
| **Điều phối** | Thứ tự gọi các khả năng kể trên | \`checkout\` | Đổi use case và cách xử lý lỗi |

Sơ đồ dưới minh họa cách phân vùng theo trách nhiệm:

~~~mermaid
flowchart LR
    subgraph Before["Trước: OrderManager"]
      P["Tính giá"]
      D["Lưu biên nhận"]
      E["Soạn và gửi email"]
      O["Điều phối checkout"]
      O --> P
      O --> D
      O --> E
    end
    subgraph After["Sau: các trách nhiệm rõ ràng"]
      S["CheckoutService"]
      Q["OrderPricing"]
      R["ReceiptRepository"]
      N["ReceiptSender"]
      S --> Q
      S --> R
      S --> N
    end
~~~

Mục tiêu không phải đạt số lớp cố định mà là tạo **ranh giới đúng với cách nghiệp vụ và phụ thuộc thay đổi**.

### 2.1. Hỏi về lý do thay đổi, không chỉ về tên phương thức

Khi gặp một lớp lớn, hãy lấy hai hoặc ba yêu cầu hoặc PR gần đây rồi hỏi:

1. Cùng một loại thay đổi có thường xuyên sửa các phương thức trong **một cụm** không?
2. Có các yêu cầu **không liên quan** liên tục chạm vào những khu vực khác nhau của cùng lớp không?
3. Một trường dữ liệu được dùng để giữ bất biến chung, hay chỉ là một phụ thuộc hạ tầng tiện đặt ở lớp này?
4. Sửa thuật toán trong một cụm có buộc thay đổi chữ ký hoặc dữ liệu của cụm khác không?
5. Có logic bị các lớp ngoài đọc trộm hoặc thao tác trực tiếp, gợi ý **Feature Envy** hoặc rò rỉ trách nhiệm không?

Số phương thức, số trường và số dòng giúp **khoanh vùng** nơi cần đọc, nhưng cách các phần đổi cùng nhau mới là bằng chứng mạnh hơn về ranh giới trách nhiệm.

### 2.2. Phân tích quan hệ giữa phương thức và dữ liệu

Một phương pháp thủ công hữu ích là lập ma trận: phương thức nào đọc/ghi trường nào, gọi phụ thuộc nào, thuộc quy tắc nghiệp vụ nào.

| Phương thức | Quy tắc giá | DB client | Email client | Chủ đề nghiệp vụ |
| --- | :---: | :---: | :---: | --- |
| \`calculateSubtotal\` | ✓ |  |  | Tổng tiền |
| \`calculateDiscount\` | ✓ |  |  | Chính sách giảm giá |
| \`saveReceipt\` |  | ✓ |  | Lưu biên nhận |
| \`composeReceiptEmail\` |  |  | ✓ | Nội dung thông báo |
| \`sendReceiptEmail\` |  |  | ✓ | Giao tiếp với kênh gửi |
| \`checkout\` | ✓ | ✓ | ✓ | Điều phối use case |

Ma trận có thể cho thấy ba cụm khác nhau và một phương thức điều phối nằm ở phía trên. Đừng dựa duy nhất vào dấu ✓: phương thức sử dụng cùng một cấu hình chung chưa chắc cùng trách nhiệm, và \`checkout\` gọi cả ba nhóm **không có nghĩa** nó phải chứa cả triển khai chi tiết của chúng.

## 3. Ví dụ trước refactoring: một lớp ôm nhiều trách nhiệm

Giả sử ứng dụng bán hàng có thao tác checkout đơn giản: tính tổng tiền các dòng hàng, giảm 10% cho khách VIP, lưu biên nhận rồi gửi email. Đầu vào đã được kiểm tra hợp lệ ở biên hệ thống; đơn giá và số lượng không âm, tổng tiền thuộc dải số an toàn; ví dụ chỉ hỗ trợ một đơn vị tiền tệ.

~~~ts
type Order = {
  id: string;
  customerEmail: string;
  tier: "regular" | "vip";
  lines: readonly {
    unitPriceCents: number;
    quantity: number;
  }[];
};

type ReceiptRecord = {
  orderId: string;
  payableCents: number;
  itemCount: number;
};

interface SqlClient {
  insertReceipt(receipt: ReceiptRecord): Promise<void>;
}

interface MailClient {
  send(
    to: string,
    subject: string,
    body: string
  ): Promise<void>;
}

class OrderManager {
  constructor(
    private readonly db: SqlClient,
    private readonly mail: MailClient
  ) {}

  async checkout(order: Order): Promise<ReceiptRecord> {
    // Trách nhiệm A: tính giá.
    let subtotalCents = 0;
    let itemCount = 0;
    for (const line of order.lines) {
      subtotalCents += line.unitPriceCents * line.quantity;
      itemCount += line.quantity;
    }
    const discountBps = order.tier === "vip" ? 1_000 : 0;
    const payableCents = Math.round(
      subtotalCents * (10_000 - discountBps) / 10_000
    );

    const receipt: ReceiptRecord = {
      orderId: order.id,
      payableCents,
      itemCount,
    };

    // Trách nhiệm B: lưu trữ.
    await this.db.insertReceipt(receipt);

    // Trách nhiệm C: soạn và gửi email.
    const subject = "Receipt for order " + receipt.orderId;
    const body = "Payable (cents): " + receipt.payableCents;
    await this.mail.send(order.customerEmail, subject, body);

    // Trách nhiệm D: điều phối trình tự checkout.
    return receipt;
  }
}
~~~

Lớp minh họa chưa quá dài, nhưng **cùng một vấn đề cấu trúc có thể trở nên nghiêm trọng khi hệ thống lớn dần**: tính giá có thêm thuế/khuyến mại; SQL phình to; email có template và bản dịch; checkout có nhiều bước. Lúc ấy, mọi thay đổi đều tập trung vào \`OrderManager\`.

Điểm cần chẩn đoán:

- Quy tắc giá bị buộc ở cùng nơi với hoạt động database và email, làm khó test phép tính riêng.
- Đổi template email có thể phải chỉnh lớp chịu trách nhiệm checkout.
- Lớp điều phối hiểu quá nhiều chi tiết cách tính và nội dung thông báo.
- Nếu thêm kênh SMS, email hoặc bảng dữ liệu mới, lớp có nguy cơ tăng số nhánh và phụ thuộc.

**Giới hạn có chủ đích của ví dụ:** quy trình "ghi dữ liệu rồi gửi email" có trạng thái thất bại từng phần: email lỗi sau khi lưu thành công. Cả trước và sau refactoring bên dưới đều giữ thứ tự và hành vi này. Trong hệ thống thật, cần quyết định về idempotency, retry và tính nhất quán (chẳng hạn dùng transactional outbox) như **một thiết kế nghiệp vụ/vận hành riêng**, thay vì âm thầm đổi nghĩa trong một refactoring.

## 4. Sau refactoring: đưa hành vi về nơi sở hữu phù hợp

Ta xác định ba ranh giới từ những lý do thay đổi độc lập:

1. **\`OrderPricing\`**: tính số tiền và số lượng từ đơn hàng; không biết database hoặc email.
2. **\`ReceiptSender\`**: đại diện cho việc gửi biên nhận; cách soạn email được đóng trong implementation tương ứng.
3. **\`CheckoutService\`**: điều phối thứ tự tính giá → lưu → gửi, dựa trên những hợp đồng rõ.

\`SqlClient\` vẫn là cổng dữ liệu của ví dụ. Nếu ứng dụng thực có SQL và mapping phức tạp, có thể thêm **\`ReceiptRepository\`** với implementation riêng; không cần tạo thêm tầng chỉ để tăng số lớp.

~~~ts
export type Order = {
  id: string;
  customerEmail: string;
  tier: "regular" | "vip";
  lines: readonly {
    unitPriceCents: number;
    quantity: number;
  }[];
};

export type ReceiptRecord = {
  orderId: string;
  payableCents: number;
  itemCount: number;
};

export interface SqlClient {
  insertReceipt(receipt: ReceiptRecord): Promise<void>;
}

export interface MailClient {
  send(
    to: string,
    subject: string,
    body: string
  ): Promise<void>;
}

export class OrderPricing {
  calculate(order: Order): ReceiptRecord {
    let subtotalCents = 0;
    let itemCount = 0;

    for (const line of order.lines) {
      subtotalCents += line.unitPriceCents * line.quantity;
      itemCount += line.quantity;
    }

    const discountBps = order.tier === "vip" ? 1_000 : 0;
    const payableCents = Math.round(
      subtotalCents * (10_000 - discountBps) / 10_000
    );

    return { orderId: order.id, payableCents, itemCount };
  }
}

export interface ReceiptSender {
  sendReceipt(
    email: string,
    receipt: ReceiptRecord
  ): Promise<void>;
}

export class EmailReceiptSender implements ReceiptSender {
  constructor(private readonly mail: MailClient) {}

  async sendReceipt(
    email: string,
    receipt: ReceiptRecord
  ): Promise<void> {
    const subject = "Receipt for order " + receipt.orderId;
    const body = "Payable (cents): " + receipt.payableCents;
    await this.mail.send(email, subject, body);
  }
}

export class CheckoutService {
  constructor(
    private readonly pricing: OrderPricing,
    private readonly db: SqlClient,
    private readonly receiptSender: ReceiptSender
  ) {}

  async checkout(order: Order): Promise<ReceiptRecord> {
    const receipt = this.pricing.calculate(order);
    await this.db.insertReceipt(receipt);
    await this.receiptSender.sendReceipt(
      order.customerEmail,
      receipt
    );
    return receipt;
  }
}
~~~

### 4.1. Vì sao ranh giới mới gắn kết hơn?

**\`OrderPricing\`** chứa các bước có chung mục đích và cùng chịu ảnh hưởng khi đổi chính sách giá. **\`EmailReceiptSender\`** biết định dạng và kênh gửi, nhưng không tính lại chính sách giảm giá. **\`CheckoutService\`** chỉ mô tả trình tự nghiệp vụ và các điểm tương tác, không cần biết công thức hay nội dung email.

Việc này có thể cải thiện khả năng bảo trì vì:

- Đổi tỷ lệ VIP: tập trung ở \`OrderPricing\` và test tính tiền.
- Đổi subject/body email: tập trung ở \`EmailReceiptSender\` và test nội dung.
- Đổi trình tự checkout hoặc chính sách khi gửi thất bại: được xem xét tại \`CheckoutService\` và test tích hợp.
- Đổi lưu trữ: triển khai lại phía \`SqlClient\` hoặc đưa mapping phức tạp vào repository.

Tuy nhiên, cấu trúc mới cũng có **chi phí**: thêm type/interface, bước chuyển tiếp và phụ thuộc qua các đối tượng cộng tác. Nếu toàn bộ ứng dụng chỉ có một luồng rất nhỏ, ít thay đổi và dễ test ngay trong một hàm, việc chia nhiều lớp có thể chưa mang lại lợi ích tương xứng. Chọn phạm vi theo nhu cầu thực tế.

### 4.2. Các điều **được giữ nguyên** trong refactoring

- Cách tính tổng: cộng \`unitPriceCents * quantity\`.
- Quy tắc VIP 10%, khách \`regular\` 0%, cùng cách làm tròn bằng \`Math.round\`.
- \`itemCount\` là tổng số lượng sản phẩm, không phải số dòng hàng.
- Thứ tự thao tác: **lưu biên nhận trước**, sau đó mới gửi email.
- Nội dung subject/body email và giá trị được trả về từ \`checkout\`.
- Nếu lưu thất bại thì không gửi email; nếu email thất bại sau khi đã lưu thì lời gọi checkout vẫn báo lỗi.

Thay tỷ lệ giảm giá, thay nội dung email hay giới thiệu outbox/retry phải được coi là **thay đổi chức năng** riêng với test mới. Khi cần giữ API cũ, có thể giữ một lớp facade \`OrderManager\` để ủy quyền sang \`CheckoutService\` trong quá trình di chuyển consumer; không bắt buộc phải đổi tất cả caller trong một lần nếu có ràng buộc tương thích.

### 4.3. Test sau khi tách lớp

Giả sử đoạn mã ở trên nằm trong \`checkout.ts\`. Trước khi refactor, nên có characterization tests cho đầu ra, thứ tự I/O và hành vi khi lỗi xảy ra. Sau refactor, tiếp tục chạy chúng. Ví dụ với Vitest:

~~~ts
import { describe, expect, it } from "vitest";
import {
  CheckoutService,
  OrderPricing,
  type ReceiptRecord,
  type SqlClient,
  type ReceiptSender,
} from "./checkout";

describe("CheckoutService", () => {
  it("tính giá VIP và lưu rồi gửi cùng biên nhận", async () => {
    const events: string[] = [];
    const saved: ReceiptRecord[] = [];
    const sent: ReceiptRecord[] = [];

    const db: SqlClient = {
      async insertReceipt(receipt) {
        events.push("save");
        saved.push(receipt);
      },
    };
    const sender: ReceiptSender = {
      async sendReceipt(email, receipt) {
        events.push("send:" + email);
        sent.push(receipt);
      },
    };

    const checkout = new CheckoutService(
      new OrderPricing(),
      db,
      sender
    );
    const order = {
      id: "o-1",
      customerEmail: "example@example.test",
      tier: "vip",
      lines: [
        { unitPriceCents: 1_000, quantity: 2 },
        { unitPriceCents: 500, quantity: 1 },
      ],
    } as const;

    const receipt = await checkout.checkout(order);
    expect(receipt).toEqual({
      orderId: "o-1",
      payableCents: 2_250, // 2_500 giảm 10%
      itemCount: 3,
    });
    expect(saved).toEqual([receipt]);
    expect(sent).toEqual([receipt]);
    expect(events).toEqual(["save", "send:example@example.test"]);
  });

  it("không gửi email khi bước lưu thất bại", async () => {
    let sendCount = 0;
    const db: SqlClient = {
      async insertReceipt() {
        throw new Error("storage unavailable");
      },
    };
    const sender: ReceiptSender = {
      async sendReceipt() {
        sendCount++;
      },
    };
    const checkout = new CheckoutService(
      new OrderPricing(),
      db,
      sender
    );

    await expect(
      checkout.checkout({
        id: "o-2",
        customerEmail: "example@example.test",
        tier: "regular",
        lines: [],
      })
    ).rejects.toThrow("storage unavailable");
    expect(sendCount).toBe(0);
  });
});
~~~

Các test này xác minh **hành vi quan sát được của quy trình**. Test riêng \`OrderPricing\` có thể dùng các ca tính tiền biên (giỏ rỗng, số lẻ làm tròn, nhiều dòng, hai loại khách). Test riêng \`EmailReceiptSender\` có thể kiểm tra format email và lỗi từ mail client. Cần test tích hợp thực tế với database và dịch vụ gửi nếu hợp đồng liên quan I/O; fake đơn giản không thay thế những kiểm chứng này.

## 5. Chọn ranh giới tách lớp: gắn kết theo **bất biến**, **dữ liệu** và **lý do thay đổi**

Chỉ nhìn một lớp có nhiều phương thức rồi chia đều thành ba phần là cách làm dễ thất bại. Nên đánh giá ranh giới mới theo ba câu hỏi:

### 5.1. Bất biến nào phải được bảo đảm cùng nhau?

**Bất biến** là điều luôn phải đúng sau các thao tác hợp lệ. Ví dụ:

- Tổng tiền của đơn phải được tính nhất quán theo quy tắc làm tròn và đơn vị tiền.
- Số lượng món không âm và cập nhật tồn kho phải theo quy tắc nghiệp vụ đã xác định.
- Một hóa đơn đã phát hành phải giữ dữ liệu lịch sử phù hợp hợp đồng.

Nếu hai phương thức phải phối hợp để duy trì một bất biến, tách chúng sang hai lớp độc lập không có ranh giới giao tiếp rõ có thể làm tăng nguy cơ trạng thái không hợp lệ. Có khi nhóm nên **giữ cùng một aggregate hoặc domain object**, và chỉ trích xuất việc gửi email hay đọc dữ liệu vốn không thuộc bất biến ấy.

### 5.2. Dữ liệu nào thực sự được sở hữu?

Một lớp sở hữu dữ liệu khi nó chịu trách nhiệm bảo vệ quy tắc thay đổi và tính hợp lệ của dữ liệu đó. Các phương thức có thể cùng đọc một DTO nhưng không cùng sở hữu nó. Ví dụ \`ReceiptSender\` đọc biên nhận để gửi thư, còn \`OrderPricing\` tính biên nhận từ đơn; cả hai sử dụng \`ReceiptRecord\` nhưng có **lý do thay đổi khác nhau**.

Khi gặp Feature Envy, hãy cân nhắc chuyển phương thức gần nơi sở hữu dữ liệu và bất biến. Nhưng nếu phần mã là adapter chuyển DTO từ hệ thống ngoài, nó có lý do chính đáng để đọc nhiều trường; chuyển nó vào DTO sinh tự động có thể làm mờ ranh giới kiến trúc.

### 5.3. Những thay đổi nào thường xuất hiện cùng nhau?

Trong lịch sử commit/PR:

- Nếu \`calculateTax\`, \`calculateDiscount\`, \`calculatePayable\` thường đổi theo cùng chính sách giá, chúng có thể cùng một module nghiệp vụ.
- Nếu \`buildEmailTemplate\` đổi theo thông điệp tiếp thị, nó không nên buộc build lại phần tính giá chỉ vì đang cùng lớp.
- Nếu nhiều file khác nhau phải sửa để đổi một điều kiện doanh nghiệp, đó có thể là **Shotgun Surgery** sau khi tách sai ranh giới.

**Đổi cùng nhau không phải luôn có nghĩa nên gộp:** một thay đổi giao thức có thể hợp lý khi cần sửa server và client cùng lúc. Hãy hiểu *nguyên nhân* thay đổi trước khi kết luận từ số file.

## 6. Lộ trình Extract Class và Move Method an toàn

Tách một Large Class nên là **chuỗi thay đổi nhỏ có khả năng kiểm chứng**, không phải thao tác chuyển mọi phương thức hàng loạt.

~~~mermaid
flowchart TD
    A["Nhận diện Large Class hoặc nhiều lý do thay đổi"] --> B["Liệt kê hành vi, trường dữ liệu và người gọi"]
    B --> C["Nhóm theo bất biến, trách nhiệm và lịch sử thay đổi"]
    C --> D["Chọn cụm có ranh giới rõ và ít phụ thuộc"]
    D --> E["Bổ sung test hành vi và hợp đồng hiện có"]
    E --> F["Extract Class / Move Method từng cụm"]
    F --> G["Giữ facade nếu cần bảo toàn API cũ"]
    G --> H["Chạy test, đo tác động phụ thuộc và hành vi"]
    H --> I{"Trách nhiệm rõ hơn, hợp đồng giữ nguyên?"}
    I -- "Có" --> J["Tiếp tục cụm tiếp theo hoặc dừng khi đủ"]
    I -- "Chưa" --> K["Điều chỉnh ranh giới hoặc hoàn tác"]
~~~

**Bước 1 — Xác định mùi thiết kế bằng tình huống cụ thể.** Thay vì "lớp có 800 dòng", hãy mô tả: "Một thay đổi template email khiến phải sửa lớp checkout và khởi tạo hệ thống tính giá trong test email".

**Bước 2 — Liệt kê trách nhiệm và phụ thuộc.** Đọc các nhóm phương thức, dữ liệu chúng dùng, các client bên ngoài và lịch sử đổi cùng nhau. Kiểm tra thao tác ghi trạng thái để tránh chia cắt bất biến.

**Bước 3 — Chọn cụm ít rủi ro nhất để trích xuất trước.** Phép tính thuần hoặc bộ định dạng thường có thể tách dễ hơn một quy trình giao dịch dữ liệu. Đặt tên trừu tượng theo khái niệm thật, không chỉ \`Helper1\` hoặc \`NewManager\`.

**Bước 4 — Tạo test đặc tả hành vi trước khi chuyển.** Bao gồm đầu ra và các tác dụng phụ như thứ tự I/O, điều kiện gửi sự kiện, lỗi và retry nếu liên quan. Test cần phản ánh hợp đồng, tránh phụ thuộc cấu trúc phương thức bên trong.

**Bước 5 — Thực hiện Extract Class/Move Method tuần tự.** Chuyển cả dữ liệu và hành vi thực sự thuộc trách nhiệm mới, cập nhật lời gọi, giữ hành vi cũ. Với API công khai, cân nhắc facade để quá trình di chuyển dần dần.

**Bước 6 — Kiểm tra chiều phụ thuộc và khả năng hiểu.** Một \`OrderPricing\` tốt thường không cần import database hoặc email. Nếu lớp mới liên tục truy cập trường private của lớp cũ qua getter/setter chỉ để hoạt động, ranh giới có thể chưa đúng.

**Bước 7 — Đánh giá chi phí mới.** Nếu một use case đơn giản bây giờ phải tạo 12 object hoặc truyền trạng thái qua 7 lớp, có thể bạn đã tách quá mức. Dừng lại khi trách nhiệm đủ rõ; không cần biến mỗi phương thức thành một class.

### 6.1. Những dấu hiệu ranh giới tách chưa tốt

| Dấu hiệu sau tách | Nguyên nhân có thể có | Điều cần xem lại |
| --- | --- | --- |
| Hai lớp liên tục gọi qua lại | Trách nhiệm hoặc bất biến bị chia không phù hợp | Có nên gom trạng thái và hành vi quan trọng vào một nơi? |
| Hầu hết phương thức nhận cùng một "god context" | Vẫn chưa xác định chủ sở hữu dữ liệu | Có nên giới hạn dữ liệu đầu vào theo hợp đồng? |
| Lớp A chỉ chuyển tiếp lời gọi sang lớp B | Tầng gián tiếp chưa tạo ra giá trị rõ | Có cần facade vì tương thích, hay có thể bỏ? |
| Thêm quy tắc phải sửa nhiều class mới | Ranh giới tạo Shotgun Surgery | Quy tắc có đang bị chia giữa nhiều lớp? |
| Test phải mock mọi thứ chỉ để kiểm tra một phép tính | Phụ thuộc I/O bị kéo vào logic nghiệp vụ | Có thể tách một phép tính thuần hoặc đảo chiều phụ thuộc không? |
| Nhiều lớp mới chia sẻ trạng thái có thể thay đổi | Bất biến thiếu chủ sở hữu duy nhất | Có nên tạo domain object điều phối trạng thái? |

## 7. Khi nào **không nên** tách lớp chỉ vì kích thước?

### 7.1. Một lớp lớn nhưng có một trách nhiệm nhất quán

Ví dụ lớp parser cho một định dạng giao thức gồm nhiều quy tắc cú pháp; hoặc lớp mô hình xử lý một aggregate có nhiều bất biến tương tác. Nó có thể rất dài, nhưng các hành vi vẫn phục vụ cùng hợp đồng và đổi theo cùng loại yêu cầu. Cần xem **độ khó hiểu thật sự**, khả năng test và mức phụ thuộc. Tách quá mức có thể khiến người đọc mất dấu luồng hoặc phân tán việc bảo đảm bất biến.

Mã **được sinh tự động** cũng có thể tạo lớp rất lớn từ một schema. Nếu phải sinh lại mỗi lần build, sửa trực tiếp file đầu ra thường không bền vững; hãy tìm nguồn sinh và đánh giá nơi thay đổi lâu dài.

### 7.2. Đẩy hết mọi thứ sang "utility" không giải quyết trách nhiệm

Di chuyển \`calculatePrice\`, \`composeEmail\` và \`saveReceipt\` từ \`OrderManager\` sang \`CommonUtils\` chỉ chuyển Large Class đến một vị trí khác. Tên \`Utility\`, \`Helper\`, \`Manager\` quá chung có thể che giấu việc nhóm chưa xác định ranh giới đúng.

### 7.3. Interface và service chỉ để đạt số lớp mong muốn

Không phải mọi lớp cần interface. Interface hữu ích khi nó mô tả năng lực tại ranh giới phụ thuộc, cho phép thay implementation hoặc cô lập I/O phù hợp. Một hàm tính giá thuần có thể dễ test mà không cần \`IPriceCalculatorFactory\`, \`DefaultPriceCalculatorImpl\` và registry.

### 7.4. Chia cắt giao dịch và bất biến

Nếu hai bước phải thành công cùng nhau theo hợp đồng nghiệp vụ, tách chúng thành hai service gọi qua mạng có thể khiến tính nhất quán khó đảm bảo hơn. Cần thiết kế giao dịch, thông điệp, idempotency và phục hồi khi lỗi trước khi quyết định ranh giới triển khai. **Extract Class trong cùng tiến trình** khác hẳn **tách thành microservice**.

## 8. Đánh giá bằng test, lịch sử thay đổi và chỉ số

Các công cụ static analysis thường gợi ý Large Class qua **số dòng, số phương thức, số trường, độ phức tạp hoặc chỉ số LCOM** (*Lack of Cohesion of Methods*). Chúng hữu ích để xếp ưu tiên đọc mã nhưng không thể tự xác định trách nhiệm nghiệp vụ.

| Bằng chứng | Giúp trả lời | Lưu ý |
| --- | --- | --- |
| **LOC, số phương thức, số trường** | Lớp nào có diện tích mã lớn cần xem xét? | Bị ảnh hưởng bởi codegen, DTO, format; lớn không tự động là sai |
| **LCOM và quan hệ phương thức–trường** | Các phương thức có tạo thành những cụm ít chia sẻ trạng thái không? | Có nhiều biến thể công thức LCOM; static analysis có thể không nắm bất biến miền nghiệp vụ |
| **Cognitive/cyclomatic complexity** | Nhánh điều khiển trong các phương thức có khó theo dõi không? | Đo phương thức hoặc khối, không chứng minh nên tách theo ranh giới nào |
| **Lịch sử co-change, code churn** | Có các vùng thay đổi theo những lý do độc lập hoặc thường xuyên sửa chung không? | Cần đọc PR để phân biệt cùng lý do với thay đổi diện rộng hợp lệ |
| **Bug, regression, thời gian review** | Việc gộp trách nhiệm có gây chi phí bảo trì thực tế không? | Bị ảnh hưởng bởi quy trình nhóm và độ khó yêu cầu |
| **Độ rộng phụ thuộc/độ phức tạp khởi tạo** | Có bao nhiêu phụ thuộc phải cung cấp chỉ để dùng hoặc test một chức năng? | Số phụ thuộc không nói hết ý nghĩa; không nên tối thiểu hóa bằng mọi giá |
| **Test hành vi và tích hợp** | Việc tách có giữ đầu ra và tác dụng phụ không? | Coverage cao không đồng nghĩa đã kiểm tra đúng trường hợp nghiệp vụ |

### 8.1. Ví dụ đánh giá trước/sau

Một nhóm đang sửa mã tính tiền và ghi nhận:

| Quan sát | Trước khi tách | Điều mong muốn sau khi tách |
| --- | --- | --- |
| Thay đổi chính sách VIP | Phải mở lớp chứa cả SQL và mẫu email | Tập trung trong \`OrderPricing\` và test chính sách |
| Test phép tính | Phải khởi tạo mock database và mailer | Test trực tiếp một hàm/phương thức tính thuần |
| Thay đổi mẫu email | Có nguy cơ ảnh hưởng code checkout | Chỉ đổi implementation gửi biên nhận và test nội dung |
| Review code | PR chứa cả chỉnh sửa tính giá và thông báo | Ranh giới trách nhiệm rõ nên dễ xem phạm vi |
| Lỗi khi lưu/gửi | Chưa rõ các trạng thái thất bại | Test quy trình và có quyết định rõ về xử lý lỗi |

Đây là **mục tiêu quan sát**, không phải kết quả chắc chắn sau mỗi refactor. Để kết luận, nhóm cần đối chiếu các PR, test và sự cố thực tế sau thay đổi. Việc lớp giảm từ 700 xuống 200 dòng là một dữ kiện, nhưng **không tự chứng minh** thiết kế đã tốt hơn.

### 8.2. Độ gắn kết không phải một con số tuyệt đối

LCOM có nhiều định nghĩa và cách tính khác nhau tùy công cụ; không nên so sánh trực tiếp số LCOM giữa các công cụ khi chưa hiểu công thức. Một lớp chỉ gồm các hàm thuần không dùng trường instance vẫn có thể là module rất gắn kết về **khái niệm**. Một lớp mà mọi phương thức đều đụng vào một \`context\` dùng chung vẫn có thể chứa nhiều lý do thay đổi.

Hãy phối hợp chỉ số với một câu hỏi nghiệp vụ: *"Những hành vi này có nên thay đổi cùng nhau không, và ai sở hữu các bất biến chúng đang bảo vệ?"*

## 9. Large Class liên quan thế nào đến những code smell khác?

Một Large Class có thể là nơi nhiều mùi thiết kế gặp nhau:

| Smell | Quan hệ thường gặp với Large Class | Cách chẩn đoán |
| --- | --- | --- |
| **Long Method** | Phương thức điều phối trong lớp lớn chứa luôn nhiều bước chi tiết | Trích xuất hành vi có mục đích rõ, kiểm tra có tạo ranh giới lớp mới không |
| **Duplicate Code** | Các quy tắc được lặp giữa các nhóm chức năng trong lớp | Xác minh cùng semantics và lý do thay đổi trước khi gom |
| **Feature Envy** | Lớp lớn liên tục thao tác dữ liệu của đối tượng khác | Xác định dữ liệu và bất biến thực sự do ai sở hữu; cân nhắc Move Method/adapter |
| **Shotgun Surgery** | Một thay đổi phải sửa nhiều phương thức rải trong lớp hoặc nhiều lớp | Tập trung lý do thay đổi vào đúng thành phần, tránh tách sai làm smell nặng hơn |
| **Large Class** | Quá nhiều vai trò, dữ liệu và phụ thuộc trong một lớp | Tìm cụm có tính gắn kết, ưu tiên ranh giới theo trách nhiệm |

Không nên áp dụng quy tắc máy móc "Large Class → Extract Class". Đôi khi chỉ cần **Extract Function**, đổi tên, giới hạn access modifier, chuyển một hành vi đang đặt sai chỗ hoặc loại bỏ một phụ thuộc thừa. Chọn kỹ thuật có **chi phí nhỏ nhất giải quyết đúng nguyên nhân**.

## 10. Ba tình huống để luyện chẩn đoán

### Tình huống A — Một \`UserManager\` chứa 60 phương thức

\`UserManager\` có phương thức xác thực mật khẩu, tính mức thành viên, gửi email chào mừng, export CSV và xóa dữ liệu người dùng. Mỗi nhóm phương thức có test riêng, nhưng khi thêm yêu cầu xuất báo cáo, developer thường phải sửa constructor và mock thêm dịch vụ mail không liên quan.

**Câu hỏi:** có nên chia thành sáu lớp vì có sáu tên nhóm phương thức?

**Hướng phân tích:** trước hết đánh giá lý do thay đổi và phụ thuộc. Những hoạt động cần chung bất biến nhận dạng người dùng có thể ở cùng một domain model/application component; xuất CSV có thể thuộc reporting; gửi email là một cổng thông báo; tính hạng thành viên là chính sách nghiệp vụ. Việc tách nên giảm phụ thuộc không liên quan, không theo số phương thức cố định.

### Tình huống B — Lớp \`ProtocolParser\` có 1.200 dòng

Một parser có nhiều phương thức đọc token, kiểm tra cú pháp và tạo cây cấu trúc theo một đặc tả giao thức. Lớp hiếm khi đổi, có golden tests và phần lớn phương thức phối hợp để giữ trạng thái parse.

**Câu hỏi:** số dòng lớn có đủ để buộc Extract Class?

**Hướng phân tích:** chưa đủ. Kiểm tra liệu parser có một trách nhiệm thống nhất, trạng thái có các bất biến cần giữ cùng nhau và test có chứng minh được hành vi không. Nếu phần parser cho một nhánh ngữ pháp phát triển độc lập, có thể trích một thành phần chuyên biệt; nếu việc chia khiến state đi lại qua nhiều object, giữ cấu trúc hiện tại có thể hợp lý hơn.

### Tình huống C — Đã tách thành nhiều lớp nhưng sửa một quy tắc cần chạm bảy nơi

Lớp \`OrderService\` được chia thành \`OrderValidator\`, \`OrderCalculator\`, \`OrderRuleMapper\`, \`OrderFormatter\`, \`OrderExecutor\`, \`OrderCoordinator\` và \`OrderHelper\`. Mỗi lần đổi quy tắc phí giao hàng đều phải sửa hầu hết các lớp.

**Câu hỏi:** vì sao số lớp tăng mà khả năng bảo trì lại giảm?

**Hướng phân tích:** ranh giới có thể được chọn theo thao tác kỹ thuật thay vì **một quy tắc nghiệp vụ thống nhất**. Hãy xem phí giao hàng thực sự được sở hữu ở đâu và những tầng trung gian nào chỉ chuyển tiếp hoặc biến đổi dữ liệu vô ích. Có thể gom quy tắc vào một \`ShippingFeePolicy\` phù hợp và đơn giản hóa điều phối, thay vì tiếp tục tạo lớp mới.

## 11. Checklist trước khi tách một Large Class

- [ ] Đã nêu được **những lý do thay đổi độc lập** đang cùng tồn tại trong lớp.
- [ ] Đã đối chiếu nhóm phương thức với **dữ liệu, bất biến và chủ sở hữu nghiệp vụ**.
- [ ] Đã xem lịch sử PR/bug để kiểm tra giả thuyết, không chỉ số dòng hoặc số phương thức.
- [ ] Đã xác định **hợp đồng công khai** và người gọi cần giữ tương thích.
- [ ] Đã có characterization tests cho đầu ra, thứ tự thao tác và lỗi quan trọng.
- [ ] Đã chọn cụm nhỏ với ranh giới rõ để thử **Extract Class** hoặc **Move Method** trước.
- [ ] Đã kiểm tra chiều phụ thuộc sau tách, tránh vòng phụ thuộc và shared mutable state không cần thiết.
- [ ] Đã cân nhắc liệu **hàm hoặc module** là đủ, hay thật sự cần thêm class/interface.
- [ ] Đã tính đến giao dịch, nhất quán dữ liệu và hiệu năng nếu các ràng buộc đó hiện hữu.
- [ ] Đã so sánh khả năng hiểu, phạm vi sửa, test và lỗi hồi quy sau thay đổi.

### Ghi nhớ

**Tách lớp theo trách nhiệm có tính gắn kết là đưa những dữ liệu và hành vi có chung bất biến, mục đích và lý do thay đổi về cùng một nơi sở hữu rõ ràng.** Large Class là tín hiệu để điều tra, không phải lệnh chia lớp theo số dòng. Hãy dùng ngữ cảnh nghiệp vụ, lịch sử thay đổi, test và các chỉ số hỗ trợ để xác định ranh giới; bảo toàn hợp đồng trong từng bước refactoring và đánh giá cả chi phí phụ thuộc mới sau khi tách.
