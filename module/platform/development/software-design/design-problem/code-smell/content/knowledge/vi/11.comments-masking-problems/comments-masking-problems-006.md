# Giữ tài liệu về ràng buộc bên ngoài và quyết định khó suy ra từ mã

Một bình luận như **“// kiểm tra dữ liệu”** đặt trước khối điều kiện dài thường chỉ lặp lại điều mà mã đã thể hiện. Nếu phải liên tục thêm bình luận để giải thích một phương thức đang làm quá nhiều việc, tên biến mơ hồ hoặc các nhánh khó hiểu, đó có thể là dấu hiệu **Comments Masking Problems**: bình luận đang che khuất vấn đề thiết kế thay vì giải quyết nó.

Tuy nhiên, phản ứng **“mã sạch thì không cần bình luận”** cũng có thể nguy hiểm. Có những lý do không thể suy ra đáng tin cậy từ tên hàm và cấu trúc mã: hợp đồng của hệ thống đối tác, phiên bản ứng dụng cũ vẫn được hỗ trợ, giới hạn của giao thức, một quyết định kiến trúc đã cân nhắc phương án khác, hoặc điều kiện vận hành được xác nhận bằng sự cố trước đây. Nếu xóa những giải thích này khi refactor, người đến sau có thể tự ý “sửa” một dòng trông kỳ lạ và làm hỏng hành vi quan trọng.

Bài thuộc chương **Bình luận che vấn đề** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là phân biệt bình luận thay thế cho thiết kế rõ ràng với **tài liệu về nguyên nhân và ràng buộc phải được giữ**, dùng ngữ cảnh, test và bằng chứng để chẩn đoán. Cách suy nghĩ này liên hệ với **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**: không xóa, không thêm và không di chuyển bình luận chỉ vì hình thức.

## 1. Bình luận che vấn đề là gì?

Một bình luận có thể trở thành *code smell* khi mã phụ thuộc vào nó để người đọc mới hiểu điều vốn nên được thể hiện bằng tên gọi, cấu trúc và ranh giới trách nhiệm.

Ví dụ:

~~~ts
function process(data: number[], limit: number): number {
  // Lọc các giá trị nhỏ hơn hoặc bằng giới hạn.
  const a = data.filter((x) => x <= limit);
  // Cộng các giá trị đã lọc.
  const b = a.reduce((s, x) => s + x, 0);
  // Trả kết quả.
  return b;
}
~~~

Trong ví dụ này, các bình luận chủ yếu thuật lại **đang làm gì**. Chúng không giải thích vì sao dùng ngưỡng bao gồm, vì sao lấy tổng, hoặc giá trị đầu ra phục vụ yêu cầu nào. Nếu tên hàm phản ánh đúng nghiệp vụ và các bước đã rõ, ta có thể viết:

~~~ts
function sumValuesWithinLimit(
  values: readonly number[],
  inclusiveLimit: number
): number {
  return values
    .filter((value) => value <= inclusiveLimit)
    .reduce((sum, value) => sum + value, 0);
}
~~~

Mã có ý định rõ hơn mà không cần ba bình luận mô tả thao tác. Tuy nhiên, đây mới là ví dụ minh họa cho **cách đặt tên và biểu đạt**. Với một API công khai đã có caller sử dụng tên **process**, không được tự ý đổi tên hoặc chữ ký nếu chưa đánh giá tương thích. Với code thực tế, phải kiểm tra các trường hợp biên và hành vi trước khi gộp các bước.

**Dấu hiệu đáng lưu ý** là một bình luận giải thích đoạn mã rất khó hiểu, nhưng vấn đề gốc có thể là:

- Tên biến **tmp**, **data**, **flag** không thể hiện ý định.
- Một **Long Method** chứa nhiều bước có thể được đặt tên và trích xuất.
- Một **Large Class** trộn quy tắc nghiệp vụ, truy cập dữ liệu và trình bày.
- Hai khối **Duplicate Code** có bình luận giống nhau, nhưng thay đổi một nơi không cập nhật nơi còn lại.
- Logic ở sai đối tượng (**Feature Envy**) nên cần bình luận dài để giải thích vì sao truy cập dữ liệu ở xa.
- Cùng một thay đổi cần chỉnh nhiều nơi (**Shotgun Surgery**) và từng nơi đều có bình luận nhắc cập nhật một danh sách tệp khác.

**Không phải mọi bình luận dài là code smell.** Một thuật toán đặc biệt, một điều khoản giao thức hoặc một quyết định không hiển nhiên có thể cần nhiều lời giải thích dù mã đã được tổ chức tốt.

## 2. Phân biệt ba câu hỏi: làm gì, vì sao, dựa trên bằng chứng nào?

Một cách hữu ích để đánh giá bình luận là phân tách:

| Câu hỏi | Nơi nên trả lời chủ yếu | Ví dụ |
| --- | --- | --- |
| **Mã làm gì?** | Tên hàm, kiểu dữ liệu, cấu trúc, API và test | **calculateNetAmount()**, **isEligibleForFreeShipping()** |
| **Vì sao làm như vậy?** | Bình luận ở đúng nơi, tài liệu thiết kế hoặc ADR khi lý do khó suy ra | “Không đổi thứ tự hai thao tác vì consumer phải thấy bản ghi sau commit” |
| **Dựa trên yêu cầu hoặc quyết định nào?** | Nguồn đặc tả, version, issue, ADR, test hợp đồng và người sở hữu | “Hợp đồng Carrier API v1, phần ánh xạ trường; cần xác minh khi ngừng hỗ trợ v1” |

Đối với quyết định dễ bị “tối ưu” sai, trả lời cả **vì sao** và **căn cứ** quan trọng hơn việc thuật lại từng lệnh. Ví dụ một đoạn mã dùng tên trường không phù hợp với chuẩn đặt tên nội bộ có thể là lựa chọn cố ý để giữ tương thích JSON với hệ thống ngoài.

### Ví dụ: bình luận thừa và bình luận có giá trị

~~~ts
// Tăng số lượng lên một đơn vị.
count += 1;
~~~

Nếu không có ngữ nghĩa đặc biệt, lời giải thích này ít giá trị.

~~~ts
// Trong hợp đồng sự kiện giả định v1, sequence bắt đầu từ 1.
// Không chuyển sang chỉ số 0 khi thay đổi bộ phát sự kiện:
// consumer cũ dùng 0 để nhận biết "chưa có sự kiện".
// Khi áp dụng thực tế, liên kết tới schema/version được phê duyệt.
sequence += 1;
~~~

Ở trường hợp thứ hai, bình luận cung cấp **ràng buộc bên ngoài và nguyên nhân**, không suy ra được từ phép cộng. Dù tên **sequence** rất rõ, chỉ nhìn mã không biết có phiên bản consumer dùng giá trị 0 làm tín hiệu hay không.

Đây là **tình huống giả định**, không phải tuyên bố về bất kỳ giao thức thực tế nào. Khi làm việc thật, một ràng buộc như vậy phải có nguồn kiểm chứng rõ ràng.

## 3. Những loại tài liệu nên giữ vì mã không tự nói lên nguyên nhân

### 3.1. Hợp đồng với hệ thống bên ngoài

Có thể bao gồm tên khóa JSON, mã trạng thái, cách làm tròn tiền, giới hạn ký tự, giá trị enum kỳ lạ, thứ tự trường trong định dạng có chữ ký, cơ chế retry, giới hạn request hoặc lỗi của một phiên bản API đối tác.

Ví dụ, mã có thể dùng khóa **order_ref** và **cod_vnd** thay vì **orderReference** và **cashOnDeliveryVnd** vì đó là tên trên đường truyền được đối tác yêu cầu. Việc giữ tài liệu giải thích **tại sao không được đổi** giúp tránh sửa nhầm trong một PR “rename cho nhất quán”.

### 3.2. Quyết định thiết kế đã cân nhắc nhiều phương án

Một thành phần dùng hàng đợi thay vì gọi trực tiếp, giữ một facade tương thích ngược, trì hoãn làm mới cache hoặc cố ý không hợp nhất hai quy tắc gần giống. Nếu lý do liên quan đến đặc tính hệ thống, trade-off, chi phí chuyển đổi hoặc quyết định liên nhóm, nên ghi lại.

Một **Architecture Decision Record (ADR)** ngắn có thể mô tả bối cảnh, phương án, lý do chọn, hệ quả và điều kiện xem lại. Bình luận cạnh mã chỉ cần trỏ tới ADR và tóm tắt ràng buộc liên quan; không nhất thiết sao chép toàn bộ câu chuyện vào mỗi hàm.

### 3.3. Bất biến miền nghiệp vụ khó thấy từ thao tác

Ví dụ **0 ≤ reserved ≤ onHand** là bất biến cần bảo vệ khi cập nhật tồn kho. Tên phương thức có thể cho biết thao tác giữ hàng, nhưng không luôn thể hiện vì sao hai biến phải được cập nhật trong cùng một giao dịch.

Nên đặt bất biến vào API/test và tài liệu thiết kế phù hợp. Bình luận hữu ích giải thích **lý do của ranh giới giao dịch** hoặc **điều kiện không được tách**, chứ không chỉ viết “// cập nhật reserved”.

### 3.4. Tương thích với dữ liệu và phiên bản lịch sử

Một hệ thống có thể còn nhận sự kiện cũ, đọc dữ liệu migration trước đây, hỗ trợ mobile client chưa cập nhật hoặc dùng alias cấu hình trong giai đoạn chuyển đổi. Những phần mã nhìn như dư thừa có thể là **đường tương thích cần thiết**.

Tài liệu nên nêu **đối tượng nào còn phụ thuộc**, cách xác minh đã hết phụ thuộc và điều kiện gỡ bỏ, thay vì ghi “legacy hack, đừng đụng”.

### 3.5. Quyết định dựa trên bảo mật, độ tin cậy và vận hành

Lý do giữ thứ tự kiểm tra quyền, idempotency, outbox, backoff hoặc giới hạn truy cập có thể không rõ khi chỉ nhìn một hàm. Tài liệu có giá trị khi nêu **mô hình rủi ro hoặc ràng buộc**, không chứa secret, token, dữ liệu nhạy cảm hay thông tin khai thác không cần thiết.

Một ràng buộc hiệu năng hoặc workaround cần có **số liệu, phạm vi môi trường và điều kiện đánh giá lại**. “Đừng sửa vì chậm” là nhận xét thiếu kiểm chứng; “ở lô dữ liệu lớn hơn N theo phép đo tại môi trường X, phương án B vượt ngân sách độ trễ” là mẫu lý do có thể được kiểm tra lại, nếu N/X là dữ liệu thực chứ không phải con số bịa.

## 4. Bình luận tốt không chỉ đúng hôm nay: phải có nguồn và giới hạn

Đối với một ràng buộc quan trọng nhưng không nhìn ra từ mã, một bình luận tốt thường trả lời được:

1. **Điều gì bắt buộc giữ?** Tên khóa, thứ tự tác dụng phụ, ngưỡng, định dạng hoặc điểm tương thích.
2. **Vì sao?** Ai phụ thuộc vào hành vi ấy, lỗi nào có thể xảy ra nếu đổi.
3. **Nguồn nào xác nhận?** Đặc tả version cụ thể, issue đã quyết định, ADR, test hợp đồng hoặc dữ liệu thực nghiệm.
4. **Phạm vi nào áp dụng?** Phiên bản API, loại client, môi trường triển khai, miền dữ liệu, thời kỳ chuyển tiếp.
5. **Khi nào xem lại?** Khi ngừng hỗ trợ v1, hết dữ liệu cũ, hoàn tất migration, hoặc thay thế thành công đối tác.
6. **Ai có quyền xác nhận?** Người/nhóm sở hữu policy hoặc integration, khi cần.

Không bắt buộc nhét cả sáu mục vào mọi comment. Với ràng buộc đơn giản, một câu **vì sao + nguồn** có thể đủ. Với quyết định ảnh hưởng nhiều module, nên dùng ADR hoặc tài liệu riêng và giữ chỉ dẫn ngắn tại mã.

**Mẫu tham khảo:**

~~~ts
/**
 * Ràng buộc: [điều bắt buộc giữ và phạm vi áp dụng].
 * Lý do: [consumer/cơ chế nào bị ảnh hưởng nếu thay].
 * Nguồn: [đường dẫn tài liệu/issue/ADR + phiên bản, khi có].
 * Xem lại khi: [điều kiện cụ thể, không chỉ "sau này"].
 */
~~~

Không ghi một URL hoặc số hiệu hợp đồng do mình đoán. Nếu chưa tìm được bằng chứng, nên ghi rõ **chưa xác minh** và xác định người cần xác nhận trước khi quyết định refactor.

## 5. Ví dụ chính: đừng xóa lý do tương thích khi tách adapter

### 5.1. Bối cảnh và hợp đồng giả định

Giả sử một dịch vụ đặt vận chuyển đang tích hợp với **Carrier V1** (một nhà cung cấp giả định). Hợp đồng tích hợp v1 được nhóm xác nhận quy định:

- Request JSON có đúng các khóa **order_ref**, **cod_vnd**, **service_code**.
- **cod_vnd** là số nguyên VND thu hộ, không đổi đơn vị khi ánh xạ.
- **service_code** nhận **"S"** cho giao tiêu chuẩn và **"E"** cho giao nhanh.
- Hàm gửi trả về một mã vận đơn dạng chuỗi từ carrier; lỗi gửi được truyền về caller theo cơ chế Promise rejection.
- Phần này là ranh giới tích hợp; tên trường của mô hình đơn hàng nội bộ **không đồng nhất** với tên trường của đối tác.

Đây là **hợp đồng minh họa để học**, không phải thông tin của một carrier có thật. Ở dự án thực, cần liên kết tới tài liệu API của đối tác, phiên bản và test tích hợp được xác nhận.

Nếu lập trình viên chỉ nhìn mã thấy **order_ref** không hợp quy tắc camelCase và đổi nó thành **orderRef**, ứng dụng có thể tiếp tục compile nhưng đối tác từ chối request. Vì vậy phải **giữ lý do** của định dạng này, đồng thời làm sạch những bình luận chỉ mô tả từng câu lệnh.

### 5.2. Các kiểu chung cho cả hai phiên bản

~~~ts
export type ShippingOrder = Readonly<{
  orderId: string;
  codVnd: number;
  express: boolean;
}>;

export type CarrierV1Payload = Readonly<{
  order_ref: string;
  cod_vnd: number;
  service_code: "S" | "E";
}>;

export interface CarrierV1 {
  createShipment(payload: CarrierV1Payload): Promise<string>;
}
~~~

Miền đầu vào được giả định hợp lệ: **orderId** không rỗng, **codVnd** là số nguyên VND không âm mà carrier hỗ trợ, **express** là boolean. Bài này không thay đổi validation; nếu hợp đồng thực yêu cầu xử lý đầu vào sai, cần bổ sung ở đúng biên với test riêng.

### 5.3. Trước: bình luận thuật lại thao tác, ràng buộc bên ngoài bị bỏ quên

Mã tiếp theo dùng các kiểu ở mục 5.2:

~~~ts
export class ShippingService {
  constructor(private readonly carrier: CarrierV1) {}

  async createShipment(order: ShippingOrder): Promise<string> {
    // Tạo request.
    const payload: CarrierV1Payload = {
      order_ref: order.orderId,
      cod_vnd: order.codVnd,
      service_code: order.express ? "E" : "S",
    };

    // Gọi carrier.
    return this.carrier.createShipment(payload);
  }
}
~~~

Hai bình luận trên chỉ mô tả **cái gì**. Chúng không chỉ ra rằng tên khóa và mã **"E"/"S"** là hợp đồng đối tác, cũng không giúp người sửa mã biết tại sao không được đổi cho “đẹp”.

### 5.4. Sau: trích xuất trách nhiệm ánh xạ và giữ lý do tại ranh giới

Các kiểu **ShippingOrder**, **CarrierV1Payload**, **CarrierV1** không đổi. Ta tách phép ánh xạ thành helper có tên:

~~~ts
/**
 * Tương thích Carrier V1 (ví dụ giả định):
 * - Wire format bắt buộc giữ order_ref, cod_vnd, service_code.
 * - "E" biểu thị express, "S" biểu thị standard.
 * Không tự đổi tên khóa theo kiểu nội bộ: client đối tác đọc
 * đúng các trường này ở request JSON.
 *
 * Trong hệ thống thật: gắn link tới đặc tả Carrier V1 đã phê duyệt
 * và test contract. Xem lại khi tất cả consumer đã rời V1.
 */
function toCarrierV1Payload(
  order: ShippingOrder
): CarrierV1Payload {
  return {
    order_ref: order.orderId,
    cod_vnd: order.codVnd,
    service_code: order.express ? "E" : "S",
  };
}

export class ShippingService {
  constructor(private readonly carrier: CarrierV1) {}

  async createShipment(order: ShippingOrder): Promise<string> {
    return this.carrier.createShipment(toCarrierV1Payload(order));
  }
}
~~~

Thay đổi này giữ nguyên constructor và phương thức công khai **createShipment**. Kết quả ánh xạ, thời điểm gọi carrier, giá trị trả về và cơ chế truyền lỗi không đổi theo miền đầu vào đã xác định. **toCarrierV1Payload** chứa trách nhiệm ánh xạ định dạng; **ShippingService** điều phối lệnh gửi. Bình luận hữu ích được giữ **gần điểm quyết định** nên người đổi tên thuộc tính dễ nhìn thấy lý do tương thích.

**Không nên biến comment thành dữ liệu duy nhất bảo vệ hợp đồng.** Phải có test tại biên để kiểm tra đúng khóa JSON, mã dịch vụ và hành vi lỗi. Với TypeScript, tên field trong type có thể giúp compiler nhưng không bảo vệ consumer ngoài repository hoặc request thực khi runtime sử dụng cách chuyển đổi khác.

### 5.5. Kiểm thử hành vi tại biên công khai

Ví dụ Vitest dùng các kiểu và lớp trong ví dụ trên:

~~~ts
import { describe, expect, it } from "vitest";
import {
  ShippingService,
  type CarrierV1,
  type CarrierV1Payload,
} from "./shipping";

describe("ShippingService - Carrier V1 contract", () => {
  it("giữ nguyên khóa và mã dịch vụ cho giao nhanh", async () => {
    const sent: CarrierV1Payload[] = [];
    const carrier: CarrierV1 = {
      async createShipment(payload) {
        sent.push(payload);
        return "SHIP-9";
      },
    };
    const service = new ShippingService(carrier);
    const order = Object.freeze({
      orderId: "ORD-9",
      codVnd: 125_000,
      express: true,
    });

    const shipmentId = await service.createShipment(order);

    expect(shipmentId).toBe("SHIP-9");
    expect(sent).toStrictEqual([{
      order_ref: "ORD-9",
      cod_vnd: 125_000,
      service_code: "E",
    }]);
    expect(order).toEqual({
      orderId: "ORD-9",
      codVnd: 125_000,
      express: true,
    });
  });

  it("giữ mã S cho giao tiêu chuẩn", async () => {
    const sent: CarrierV1Payload[] = [];
    const carrier: CarrierV1 = {
      async createShipment(payload) {
        sent.push(payload);
        return "SHIP-10";
      },
    };
    const service = new ShippingService(carrier);

    await service.createShipment({
      orderId: "ORD-10",
      codVnd: 0,
      express: false,
    });

    expect(sent).toStrictEqual([{
      order_ref: "ORD-10",
      cod_vnd: 0,
      service_code: "S",
    }]);
  });

  it("không nuốt lỗi từ carrier", async () => {
    const carrier: CarrierV1 = {
      async createShipment() {
        throw new Error("CARRIER_UNAVAILABLE");
      },
    };

    const service = new ShippingService(carrier);
    await expect(service.createShipment({
      orderId: "ORD-11",
      codVnd: 20_000,
      express: false,
    })).rejects.toThrow("CARRIER_UNAVAILABLE");
  });
});
~~~

Test này kiểm tra payload dưới dạng object mà adapter gửi đi. Trong tích hợp thật, cần thêm **contract/integration test** tại tầng serialization và HTTP (nếu Carrier V1 dùng HTTP): tên khóa JSON sau serialize, mã HTTP, timeout, retry, chữ ký request nếu có, khả năng đọc response và lỗi theo đặc tả. Chúng ta **chưa chạy test** trong bài minh họa; độ chính xác của các cam kết thực tế phải được kiểm chứng với tài liệu đối tác.

## 6. Trích xuất mã không có nghĩa là xóa mọi bình luận

Khi cải thiện **Long Method** hoặc **Large Class**, có thể có hai thay đổi đồng thời:

1. **Thay cấu trúc để mã tự giải thích phần “làm gì”:** đặt tên bước, tách logic thuần, chuyển trách nhiệm sang đúng thành phần, bỏ bình luận từng dòng nếu không bổ sung thông tin.
2. **Giữ tri thức không nằm trong thuật toán:** lý do một nhánh không được tối ưu, hợp đồng của phiên bản cũ, quyết định tránh một cách thiết kế tưởng như đơn giản hơn.

Ví dụ ở phần 5, **toCarrierV1Payload** làm rõ việc ánh xạ. Bình luận mới không cần viết **“// đọc orderId”** hoặc **“// tạo JSON”**. Nó cần giữ lý do các tên khóa bên ngoài không được thay đổi. Nếu sau này **Carrier V1** bị thay bằng một giao thức khác, bình luận phải được xem lại; không giữ một lời giải thích đã hết hiệu lực.

### 6.1. Di chuyển bình luận cùng quyết định mà nó mô tả

Nếu logic được chuyển từ controller sang mapper, comment giải thích một ràng buộc *của mapper* nên đi cùng mapper. Nếu lý do thuộc hợp đồng HTTP công khai, có thể đặt trong đặc tả API và link từ adapter. Nếu quyết định ảnh hưởng nhiều module, chuyển sang ADR hoặc tài liệu kiến trúc, tránh sao chép cùng một đoạn giải thích tại mười chỗ.

**Tránh “orphan comment”:** bình luận còn ở vị trí cũ nhưng mã liên quan đã chuyển đi, khiến người đọc hiểu sai ranh giới trách nhiệm.

### 6.2. Không dùng comment để hợp thức hóa logic sai

~~~ts
// Do nghiệp vụ đặc biệt nên phải dùng > thay vì >=.
const eligible = order.totalVnd > 500_000;
~~~

Bình luận này không đủ làm bằng chứng cho quyết định khác thường. Cần hỏi:

- Đặc tả nói “trên 500.000” hay “từ 500.000 trở lên”?
- Ai xác nhận và các caller nào đang phụ thuộc?
- Test ở đúng ngưỡng 500.000 có khớp yêu cầu không?

Nếu không có nguồn xác nhận, phải coi đây là **giả thuyết chưa kiểm chứng**, không phải ràng buộc hợp lệ chỉ vì được viết trong comment.

## 7. Khi nào dùng comment, khi nào dùng tài liệu khác?

| Loại thông tin | Nơi thích hợp | Ví dụ |
| --- | --- | --- |
| Tên biến và thao tác đơn giản | **Code tự diễn đạt** | **calculateTotalVnd()** thay cho **// tính tổng** |
| Một giới hạn kỹ thuật ngay tại dòng mã | **Bình luận ngắn cạnh mã** | Vì sao phải giữ tên trường trên đường truyền |
| Tiền điều kiện/hậu điều kiện của API công khai | **API docs, contract/schema và test**; có thể có docstring | Giá trị trả về, mã lỗi, thứ tự kết quả |
| Quyết định kiến trúc giữa các phương án | **ADR** và link từ nơi chịu ảnh hưởng | Chọn outbox thay vì phát event trực tiếp |
| Quy trình triển khai, khôi phục, migration | **Runbook, migration plan** | Thứ tự nâng cấp các phiên bản chạy song song |
| Quy tắc nghiệp vụ có nhiều ngoại lệ | **Đặc tả chính sách và test quyết định** | Bảng điều kiện miễn phí vận chuyển |
| Workaround có điều kiện hết hạn | **Comment gần mã + issue/owner + test** | Chỉ giữ cho một phiên bản đối tác còn hoạt động |

Không có một vị trí duy nhất đúng cho mọi hệ thống. Quy tắc chung là **đặt thông tin ở nơi người thay đổi sẽ tìm**, đồng thời chỉ giữ **một nguồn quyết định chuẩn** để tránh các bản sao của tài liệu mâu thuẫn nhau.

### 7.1. Một ADR tối thiểu có thể trông như thế nào?

Khi một quyết định ảnh hưởng nhiều thành phần, nội dung sau có thể làm mẫu (chỉ minh họa, không phải tài liệu hiện có):

~~~md
# ADR: Giữ adapter tương thích Carrier V1

- Trạng thái: Đang áp dụng
- Bối cảnh: Carrier V1 nhận khóa JSON và mã dịch vụ khác tên nội bộ.
- Quyết định: Dùng adapter chuyển đổi tại biên; domain không phụ thuộc
  vào cấu trúc request của carrier.
- Phương án đã cân nhắc: Đưa tên trường carrier vào toàn bộ domain.
- Lý do không chọn: Tăng coupling và làm thay đổi các caller nội bộ.
- Hệ quả: Cần mapper và contract test cho mỗi phiên bản carrier.
- Xem lại khi: Không còn tích hợp hoặc dữ liệu cần xử lý theo V1.
- Bằng chứng cần đính kèm: Link đặc tả API V1, test, owner tích hợp.
~~~

Comment cạnh mapper chỉ cần nhắc *“Ràng buộc wire format Carrier V1; xem ADR và test contract”*. Khi có ADR, phải giữ link có thể truy cập trong môi trường làm việc và cập nhật trạng thái khi quyết định thay đổi.

## 8. Xác minh một bình luận về ràng buộc trước khi tin hoặc xóa

**Bình luận là dữ liệu có thể cũ.** Trong code legacy, có thể gặp câu “không thay đổi vì hệ thống X không hỗ trợ” nhưng X đã nâng cấp nhiều năm trước. Ngược lại, có thể không thấy bằng chứng vì consumer nằm ngoài repository. Vì vậy, cần chẩn đoán:

### Bước 1 — Đặt giả thuyết và câu hỏi phản chứng

Ví dụ: “Tồn tại một client cũ phụ thuộc khóa **order_ref**, nên không được đổi thành **orderRef**”. Để kiểm chứng, cần tài liệu version, contract test, log sử dụng hoặc người phụ trách tích hợp. Bằng chứng phản chứng có thể là đặc tả và dữ liệu triển khai xác nhận **tất cả** consumer đã chuyển sang phiên bản khác.

### Bước 2 — Phân loại mức độ tin cậy

| Trạng thái bằng chứng | Diễn giải | Cách xử lý |
| --- | --- | --- |
| Có đặc tả chính thức đúng version và test phù hợp | Ràng buộc có cơ sở mạnh | Giữ comment giải thích, liên kết nguồn và bảo vệ bằng test |
| Có issue/quyết định cũ nhưng chưa biết consumer nào còn hoạt động | Có lý do lịch sử, phạm vi hiện tại chưa chắc | Giữ tạm với nhãn cần xác minh; hỏi owner và quan sát |
| Chỉ có comment “đừng sửa” không nêu nguồn | Chưa đủ cơ sở để kết luận | Không xóa ồ ạt; điều tra và thu thập dữ liệu |
| Nguồn mới và test chứng minh ràng buộc đã hết | Có thể xem xét đơn giản hóa | Tách thay đổi tương thích/migration, loại bỏ code và comment cùng lúc nếu an toàn |
| Comment mâu thuẫn với code, test hoặc đặc tả | Có nguy cơ tài liệu sai | Giải quyết mâu thuẫn trước khi coi comment là sự thật |

### Bước 3 — Kiểm tra hành vi ở ranh giới

Đối với ràng buộc API: dùng contract test hoặc integration test. Với bất biến: test các thao tác cập nhật trạng thái và trường hợp đồng thời thích hợp. Với quyết định hiệu năng: kiểm tra phép đo ở môi trường tương đương. Với tương thích phiên bản: kiểm tra consumer còn sử dụng và dữ liệu chưa migrate.

### Bước 4 — Cập nhật code, tài liệu và test cùng thay đổi

Nếu ràng buộc vẫn tồn tại, giữ lý do và làm rõ nguồn. Nếu ràng buộc đã hết, có thể bỏ workaround kèm test xác nhận đường mới. Nếu cần thay đổi hành vi đã cam kết, đó là **bug fix, tính năng hoặc migration**, không nên giấu trong PR “xóa comment thừa”.

## 9. Giữ tài liệu sống cùng mã, tránh tài liệu gây hiểu nhầm

### 9.1. Tính gần gũi và truy xuất nguồn gốc

Thông tin quan trọng nên xuất hiện tại nơi người sửa mã nhìn thấy, hoặc có liên kết rõ đến nguồn chuẩn. Nếu cùng một ràng buộc được chép vào mười nơi, khi nó thay đổi sẽ phải sửa cả mười bản; tài liệu khi đó có thể trở thành một dạng **Duplicate Code về tri thức**.

### 9.2. Điều kiện hết hiệu lực phải đủ cụ thể

Một comment **“TODO: xóa hack sau”** gần như không giúp gì. Tốt hơn là nêu *“Xem lại khi không còn bản app sử dụng API v1 và đã hết hàng đợi sự kiện cũ; kiểm tra dashboard/consumer inventory tương ứng trước khi gỡ”*. Ở dự án thật, gắn issue hoặc owner để điều kiện này có người chịu trách nhiệm xác minh.

### 9.3. Review comment như review code

Trong pull request, khi thay đổi điều kiện nghiệp vụ, API, giao dịch hoặc adapter, reviewer cần hỏi bình luận liên quan có còn đúng không. Một bình luận lỗi thời nguy hiểm vì nó **tạo tự tin sai** về nguyên nhân một quyết định.

### 9.4. Không ghi bí mật và dữ liệu nhạy cảm

Không đưa credentials, key, token, dữ liệu người dùng, thông tin hệ thống mật hoặc chi tiết lỗ hổng không cần thiết vào comment/ADR phổ biến. Thay vào đó, mô tả **yêu cầu bảo mật** ở mức giúp người bảo trì hiểu giới hạn, và dẫn đến kho tài liệu có quyền truy cập phù hợp.

### 9.5. Cẩn thận với comment phủ định

Những câu như **“không được thay đổi logic này”** cần lý do, phạm vi và khả năng kiểm chứng. Nếu tất cả được đóng khung thành cấm sửa vĩnh viễn, nhóm có thể bị kẹt với thiết kế kém dù ràng buộc gốc đã hết.

## 10. Liên hệ với năm code smell thường gặp

| Code smell | Comment có thể đang che điều gì? | Thông tin nào vẫn phải giữ khi refactor? |
| --- | --- | --- |
| **Long Method** | Các đoạn **// bước 1**, **// bước 2** che trách nhiệm có thể tách | Ràng buộc thứ tự, điều kiện lỗi, tác dụng phụ và lý do nghiệp vụ của từng bước nếu khó suy ra |
| **Large Class** | Các phần **// payment**, **// shipment**, **// report** che nhiều lý do thay đổi | API công khai, bất biến dùng chung, ranh giới transaction và quyết định kiến trúc |
| **Duplicate Code** | Hai khối giống nhau cùng có comment nhưng khác ngưỡng hoặc ngoại lệ | Nguồn chính sách, điều kiện biên và lý do hai chính sách giống/khác |
| **Feature Envy** | Comment dài giải thích vì sao một method liên tục đọc trạng thái đối tượng khác | Chủ sở hữu bất biến và ràng buộc tích hợp có thể cản việc Move Method |
| **Shotgun Surgery** | Các comment **“nhớ cập nhật A, B, C”** ghi nhận thay đổi lan truyền | Hợp đồng xuyên tầng và lý do cần giữ các cập nhật độc lập |

Comment có thể giúp **phát hiện** code smell, nhưng không tự động xác định kỹ thuật giải quyết. Trước khi dùng **Extract Function, Extract Class, Move Method** hoặc trích xuất điều kiện chung, cần tìm bằng chứng về trách nhiệm và hợp đồng. Một sơ đồ bước ngắn không đủ thay cho việc hiểu tác động thực tế.

## 11. Bài tập tình huống

### Tình huống A — Xóa hết comment để “làm sạch”

Một lập trình viên thấy ba comment trong mã:

~~~ts
// Lấy id.
const id = order.id;

// Đối tác v1 dùng order_ref; không được đổi wire key
// khi client của họ chưa nâng cấp.
const payload = { order_ref: id };

// Trả kết quả.
return payload;
~~~

**Câu hỏi:** Comment nào nên bỏ hoặc sửa? Comment nào phải giữ? Cần làm gì trước khi tin lời khẳng định về đối tác v1?

**Gợi ý:** Hai comment thuật lại thao tác hầu như không thêm tri thức và có thể bỏ khi code đã rõ. Comment về **order_ref** có lý do tương thích đáng giữ, nhưng cần link đúng version đặc tả, owner và contract test. Nếu chưa biết đối tác còn dùng v1, đánh dấu cần xác minh thay vì tự ý xóa hoặc tự cho rằng comment đúng vĩnh viễn.

### Tình huống B — Workaround đã tồn tại nhiều năm

Một đoạn mã có comment **“Giữ độ trễ 100 ms vì lỗi của nhà cung cấp”**. Không ai biết nhà cung cấp đang ở phiên bản nào; trong những lần deploy gần đây không thấy lỗi.

**Câu hỏi:** Có nên xóa ngay độ trễ và comment không?

**Gợi ý:** Chưa. Cần kiểm tra issue, version, tài liệu vendor, test tương thích và dữ liệu vận hành; đồng thời xem độ trễ có đang giúp tránh một race condition do hệ thống mình tạo ra không. Nếu bằng chứng xác nhận workaround không còn cần, thay đổi với test/quan sát và cơ chế rollback. Đừng suy từ “không thấy lỗi gần đây” thành “ràng buộc đã biến mất”.

### Tình huống C — Hai chính sách giống nhau nhưng có comment riêng

Hai service có công thức giảm phí giống nhau. Một bên có comment **“quy tắc khuyến mãi bán lẻ”**, bên kia **“ưu đãi theo hợp đồng đối tác”**.

**Câu hỏi:** Có nên xóa hai comment và gom logic để loại Duplicate Code?

**Gợi ý:** Cần xem đặc tả, chủ sở hữu chính sách, lịch thay đổi và test. Hai biểu thức giống nhau về cú pháp không chắc cùng ngữ nghĩa. Nếu hai chính sách thay đổi độc lập, giữ riêng có thể đúng; comment nên giải thích nguồn quyết định, không chỉ đặt nhãn.

### Tình huống D — Chuyển phương thức vào lớp khác

Một **OrderService** có bình luận rằng thao tác lưu đơn phải hoàn tất trước khi phát **order.created** vì consumer đọc database. Nhóm muốn Extract Class và chuyển phát sự kiện vào helper mới, đồng thời đổi thứ tự gọi để code ngắn hơn.

**Câu hỏi:** Đổi nào là refactoring, đổi nào có nguy cơ thay hợp đồng? Đặt comment và test ở đâu?

**Gợi ý:** Tách trách nhiệm có thể là refactoring nếu hành vi giữ nguyên. Đảo thứ tự **publish** và **save** có thể vi phạm ràng buộc quan sát được và cần được xử lý như thay đổi kiến trúc có chủ đích, không phải dọn mã. Đặt lý do ở ranh giới điều phối/commit hoặc ADR; bảo vệ thứ tự và đường lỗi bằng integration/contract test phù hợp.

### Tình huống E — Comment mâu thuẫn với code

Comment ghi **“khách hàng đủ điều kiện khi tổng tiền từ 500.000 đồng”**, nhưng biểu thức thực tế là **totalVnd > 500_000**. Một người đề xuất đổi ngay comment thành **“trên 500.000”**.

**Câu hỏi:** Vì sao cách làm này có thể nguy hiểm?

**Gợi ý:** Điều quan trọng là hợp đồng nghiệp vụ thật sự, không phải chọn để comment và code trông nhất quán. Xác minh với nguồn chính sách và test tại đúng 500.000. Nếu code sai, sửa bug bằng test riêng; nếu comment cũ, sửa tài liệu. Không biến một hành vi sai thành “quy tắc” chỉ bằng đổi lời giải thích.

## 12. Checklist review bình luận trong một thay đổi refactoring

1. **Ý định:** Comment này giải thích *làm gì* mà mã đã cho thấy, hay cung cấp *vì sao* không thể suy ra?
2. **Bằng chứng:** Ràng buộc có nguồn, version, owner hoặc test để kiểm chứng không?
3. **Phạm vi:** Nó áp dụng cho caller, dữ liệu, hệ thống đối tác hoặc môi trường nào?
4. **Vị trí:** Bình luận có nằm gần quyết định mà nó giải thích, hay là tài liệu rơi rớt sau khi Move Method/Extract Class?
5. **Hợp đồng:** Có giá trị trả về, ngoại lệ, thứ tự tác dụng phụ, transaction hoặc API phải giữ nguyên không?
6. **Đồng bộ:** Comment, test, đặc tả và code hiện tại có mâu thuẫn nhau không?
7. **Thời hạn:** Có điều kiện cụ thể để đánh giá lại workaround hoặc đường tương thích không?
8. **Tối giản:** Có thể dùng tên hàm, kiểu dữ liệu hoặc phân chia trách nhiệm để bỏ phần comment dư thừa mà vẫn giữ tri thức quan trọng không?
9. **An toàn:** Comment có vô tình đưa bí mật hoặc dữ liệu nhạy cảm vào source không?
10. **Quyết định:** Bỏ, viết lại, di chuyển, bổ sung nguồn hoặc giữ nguyên comment dựa trên bằng chứng nào?

## Ghi nhớ

- **Comments Masking Problems** nhắc ta kiểm tra liệu bình luận đang thay thế cho tên gọi và cấu trúc rõ ràng. Không nên dùng bình luận để hợp thức hóa Long Method, Large Class hoặc trách nhiệm đặt sai chỗ.
- **Không xóa tài liệu về lý do khó suy ra từ code**, đặc biệt là hợp đồng bên ngoài, quyết định kiến trúc, bất biến, tương thích ngược và ràng buộc vận hành còn hiệu lực.
- **Comment tốt ưu tiên “vì sao” và nguồn bằng chứng.** Ràng buộc quan trọng nên có version, phạm vi, owner hoặc điều kiện xem lại, cùng test ở biên thích hợp.
- **Refactoring có thể thay đổi cấu trúc nhưng phải giữ hành vi đã cam kết.** Khi di chuyển logic, hãy di chuyển hoặc cập nhật tài liệu liên quan, kiểm tra test hợp đồng và tránh để lại comment lỗi thời.
- **Giữ hay xóa comment là một quyết định chẩn đoán**, không phải quy tắc theo số dòng hoặc sở thích phong cách. Dùng ngữ cảnh, đặc tả, lịch sử thay đổi, test và bằng chứng vận hành để chọn cách xử lý.
