# Đổi tên an toàn khi có hợp đồng công khai, cấu hình hoặc cơ chế phản chiếu

Đổi tên (*Rename*) thường là thao tác refactoring đầu tiên khi một biến, phương thức hay lớp không còn thể hiện đúng ý định thiết kế. Chẳng hạn, **data** không cho biết đó là dữ liệu đơn hàng hay kết quả thanh toán; **process()** không thể hiện bước xử lý; **customerId** có thể gây hiểu nhầm nếu thực tế trường này lưu mã người mua. Tên rõ ràng giúp người đọc nhận ra trách nhiệm và giảm nguy cơ sửa sai.

Tuy nhiên, **không phải tên nào cũng chỉ là chi tiết nội bộ**. Một tên có thể đã trở thành trường JSON của API, tên biến môi trường, khóa cấu hình, tên cột dữ liệu, định danh sự kiện, phương thức được tìm bằng reflection hoặc một phần của giao diện thư viện. Khi đó, việc dùng chức năng *Rename Symbol* trong IDE có thể sửa được tham chiếu ở thời điểm biên dịch nhưng vẫn làm hỏng những bên gọi chỉ xuất hiện lúc chạy.

Bài học thuộc chương **Tên gọi và ý định**, trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ dùng tư duy nhận diện code smell và kiểm chứng bằng ngữ cảnh, test, chỉ số để chọn cách đổi tên phù hợp. Mục tiêu là làm tên thể hiện đúng trách nhiệm, đồng thời giữ nguyên hành vi đã cam kết hoặc quản lý minh bạch một thay đổi hợp đồng khi thật sự cần thiết.

## 1. Khi nào đổi tên là refactoring?

**Refactoring** là thay đổi cấu trúc nội bộ nhằm giúp mã dễ hiểu và dễ bảo trì hơn mà không cố ý thay đổi hành vi quan sát được theo hợp đồng hiện hành. Đổi **discountRate** thành **promotionRate** trong phạm vi một hàm có thể là refactoring thuần túy nếu đó thực sự là cách diễn đạt chính xác hơn, tất cả chỗ dùng được cập nhật và kết quả vẫn giữ nguyên.

Ngược lại, đổi trường JSON **customerId** thành **buyerId** trong một API đang được ứng dụng di động sử dụng có thể khiến client không đọc được mã người mua. Dù lập trình viên chỉ muốn cải thiện tên gọi, đây là **thay đổi hợp đồng bên ngoài** nếu chưa giữ được tương thích.

Phân biệt các tình huống:

| Loại tên | Ví dụ | Rủi ro khi đổi | Cách tiếp cận |
| --- | --- | --- | --- |
| Biến cục bộ, hàm private chỉ dùng qua tham chiếu tĩnh | **result**, **calculate()** | Thường thấp, nhưng vẫn có thể liên quan tới code động hoặc công cụ phân tích | Dùng Rename Symbol, xem diff, type-check và chạy test thích hợp |
| API của thư viện hoặc phương thức public | **PaymentClient.charge()** | Consumer ngoài repository có thể biên dịch hoặc chạy lỗi | Đánh giá khả năng tương thích nguồn/binary; giữ adapter/deprecation hoặc lên phiên bản |
| Tên trường trên đường truyền | JSON **customerId**, GraphQL field, protobuf field number/name | Client, tài liệu hoặc bộ sinh mã có thể phụ thuộc vào tên | Giữ tên ở biên bằng mapping/annotation; nếu đổi, có kế hoạch nâng phiên bản |
| Khóa cấu hình hoặc biến môi trường | **PAYMENT_ENDPOINT**, **retry.maxAttempts** | Triển khai có thể không khởi động hoặc dùng cấu hình mặc định ngoài ý muốn | Giữ khóa cũ hoặc chuyển tiếp có alias, kiểm thử và kế hoạch loại bỏ |
| Tên được tra cứu tại runtime | Reflection **getMethod("execute")**, tên bean, plugin ID | Compiler không phát hiện chuỗi/metadata chưa cập nhật | Tìm điểm tra cứu, test runtime, giữ tên cũ khi bên ngoài còn phụ thuộc |
| Tên trong hệ thống lưu trữ và tích hợp | Cột SQL, queue, event type, cache key | Ảnh hưởng dữ liệu lịch sử và hệ thống chạy phiên bản khác nhau | Migration theo giai đoạn, tương thích producer/consumer và theo dõi triển khai |

**Một tên có thể thuộc nhiều loại cùng lúc.** Phương thức public của Java có thể đồng thời được gọi trực tiếp, được tìm bằng reflection và được một framework xuất thành HTTP route. Đổi tên an toàn đòi hỏi kiểm tra tất cả các vai trò đó.

## 2. Tên tốt phải làm rõ ý định nào?

Tên mang giá trị khi người đọc có thể dự đoán trách nhiệm và quy tắc của thành phần. Hãy hỏi:

1. **Đối tượng nào?** Đó là đơn hàng, giỏ hàng, khách hàng hay tài khoản thanh toán?
2. **Hành động hay dữ liệu gì?** Hàm kiểm tra, tính toán, ghi dữ liệu hay phát sự kiện? Một phương thức tên **validateOrder()** không nên vừa trừ tiền vừa gửi email mà không thể hiện trách nhiệm.
3. **Đơn vị và điều kiện biên nào quan trọng?** **priceVnd**, **timeoutMs**, **isEligibleForDiscount** dễ hiểu hơn **price**, **timeout**, **valid** khi ý nghĩa không thể đoán từ ngữ cảnh.
4. **Tên phản ánh hợp đồng hay chi tiết triển khai?** Bên gọi cần biết thao tác **reserveInventory()**, không nhất thiết cần biết nội bộ dùng SQL hay cache.
5. **Tên có bền với thay đổi nghiệp vụ không?** Một hàm tên **getVipDiscount()** có thể sai ý định nếu hiện nay áp dụng cho nhiều nhóm thành viên; cần xác minh trước khi đổi.

Tên dài không mặc nhiên tốt; tên ngắn không mặc nhiên xấu. **i** trong vòng lặp nhỏ có thể rõ ràng hơn một tên rất dài, còn **amount** trong giao dịch đa tiền tệ dễ mơ hồ nếu thiếu đơn vị hoặc loại tiền.

Liên hệ với các code smell của module:

| Code smell | Vai trò của tên gọi | Điều cần kiểm chứng trước khi đổi |
| --- | --- | --- |
| **Long Method** | Tên của các bước được Extract Function có thể bộc lộ ý định và nhóm trách nhiệm | Có thực sự tồn tại các bước độc lập, hay chỉ đang chia nhỏ một thuật toán nhất quán? |
| **Large Class** | Tên lớp như **OrderService** có thể che giấu nhiều vai trò; Extract Class cần tên theo trách nhiệm thực | Các nhóm trạng thái/phương thức có bất biến chung và lý do thay đổi riêng không? |
| **Duplicate Code** | Hai hàm tên khác nhau nhưng giống logic có thể biểu diễn cùng hoặc khác chính sách | Hai chính sách có thật sự cùng ngữ nghĩa, cùng chủ sở hữu và vòng đời thay đổi? |
| **Feature Envy** | Tên phương thức và đối tượng sở hữu giúp thấy logic đang ở sai chỗ | Di chuyển phương thức có phá hợp đồng hoặc bất biến của đối tượng không? |
| **Shotgun Surgery** | Tên một quy tắc xuất hiện ở nhiều module có thể là manh mối của trách nhiệm phân tán | Nhiều nơi cùng thay đổi vì quy tắc lặp hay vì yêu cầu hợp lệ đi qua nhiều tầng? |

**Đổi tên chỉ chữa được sự mơ hồ về cách diễn đạt.** Nếu một phương thức thực sự mang nhiều trách nhiệm, đổi từ **processOrder()** thành **processOrderAndChargeAndNotify()** làm vấn đề dễ thấy hơn, nhưng không tự giải quyết cấu trúc. Cần chẩn đoán nguyên nhân và chọn refactoring tiếp theo dựa trên bằng chứng.

## 3. Phân loại phạm vi ảnh hưởng trước khi Rename

Trước khi đổi tên, hãy vẽ đường đi từ định nghĩa tới mọi nơi có thể dùng tên:

~~~text
           Tên trong mã nguồn
                   |
       +-----------+-----------+
       |                       |
Tham chiếu tĩnh            Tham chiếu động
(import, gọi hàm,          (chuỗi, metadata,
 kiểu dữ liệu)              annotation, config)
       |                       |
IDE / compiler có       Compiler có thể
thể phát hiện           không phát hiện
       |                       |
       +-----------+-----------+
                   |
      Hợp đồng với consumer
    (API, library, DB, event)
                   |
         Phải test tại biên
~~~

Phần tham chiếu tĩnh thường được IDE và compiler hỗ trợ tốt. **Tham chiếu động** có thể được xây dựng từ chuỗi, JSON, tên lớp do cấu hình cung cấp hoặc giá trị lấy từ nơi khác. Vì vậy, chức năng Rename Symbol không thay thế được việc kiểm tra hợp đồng.

Với mỗi tên định đổi, lập bảng nhỏ:

| Câu hỏi | Ví dụ nguồn bằng chứng |
| --- | --- |
| Ai đang gọi hoặc đọc tên đó? | Các caller, nơi import, ứng dụng đối tác, OpenAPI, GraphQL schema, tài liệu tích hợp |
| Tên có tồn tại ngoài mã nguồn không? | Env file, secret manager, deployment manifest, SQL migration, queue config, annotation |
| Có runtime lookup không? | Reflection, plugin registry, dependency injection, serializer, route registration |
| Có phiên bản cũ chạy cùng lúc không? | Rolling deployment, worker nền, mobile client chưa cập nhật |
| Đổi tên có đổi kết quả, lỗi hoặc tác dụng phụ không? | Contract test, integration test, characterization test, log và metric |
| Có chủ sở hữu hợp đồng không? | Nhóm quản lý API, hệ thống thanh toán, vận hành hạ tầng, đối tác tích hợp |

Không nên suy ra “không có caller” chỉ vì tìm kiếm trong một repository không thấy kết quả. Một API công khai hoặc package đã phát hành có thể được dùng bởi code và phiên bản ứng dụng mà ta không truy cập được.

## 4. Ví dụ chính: đổi tên nội bộ nhưng giữ trường JSON công khai

Giả sử API hiện trả thông tin đơn hàng:

~~~json
{
  "orderId": "ORD-7",
  "customerId": "CUS-12",
  "totalVnd": 250000
}
~~~

Trong mô hình nghiệp vụ, thuộc tính nội bộ **customerId** thực tế chứa mã **người mua (buyer)**. Nhóm muốn đặt lại tên để phù hợp ý định. Tuy nhiên, các client API vẫn đang đọc khóa **customerId** và hợp đồng công khai chưa được phép đổi.

### Trước khi đổi tên

Ví dụ TypeScript dưới đây dùng dữ liệu trong bộ nhớ để tập trung vào vấn đề tên gọi:

~~~ts
type OrderRow = Readonly<{
  id: string;
  customerId: string;
  totalVnd: number;
}>;

const orders = new Map<string, OrderRow>([
  ["ORD-7", {
    id: "ORD-7",
    customerId: "CUS-12",
    totalVnd: 250_000,
  }],
]);

export function getOrderResponse(orderId: string) {
  const order = orders.get(orderId);
  if (!order) return null;

  return {
    orderId: order.id,
    customerId: order.customerId,
    totalVnd: order.totalVnd,
  };
}
~~~

Ở đây, **OrderRow** là kiểu nội bộ, không được xuất khỏi module. Hợp đồng mà bên gọi quan sát là chữ ký của **getOrderResponse** và cấu trúc kết quả trả về, trong đó trường **customerId** hiện là tên trên đường truyền.

### Sau khi đổi tên an toàn

~~~ts
type OrderRow = Readonly<{
  id: string;
  buyerId: string;
  totalVnd: number;
}>;

const orders = new Map<string, OrderRow>([
  ["ORD-7", {
    id: "ORD-7",
    buyerId: "CUS-12",
    totalVnd: 250_000,
  }],
]);

export function getOrderResponse(orderId: string) {
  const order = orders.get(orderId);
  if (!order) return null;

  return {
    orderId: order.id,
    customerId: order.buyerId,
    totalVnd: order.totalVnd,
  };
}
~~~

Phần nội bộ giờ dùng **buyerId**, thể hiện đúng ý định. Ranh giới công khai vẫn trả khóa **customerId**, giá trị và cách xử lý đơn không tồn tại đều giữ nguyên. Phép ánh xạ rõ ràng nằm ngay nơi chuyển mô hình nội bộ thành dạng công khai.

**Điểm dễ mắc lỗi:** thay thành **return { orderId: order.id, buyerId: order.buyerId, ... }** sẽ đổi tên khóa JSON; TypeScript có thể biên dịch bình thường nhưng consumer đọc **customerId** sẽ nhận **undefined**. Tương tự, nếu sau này **OrderRow** là kiểu xuất cho các module khác hoặc là dạng ánh xạ trực tiếp tới cột SQL, việc đổi tên cần được đánh giá thêm ở chính những ranh giới đó.

### Test hợp đồng bên gọi

Kiểm thử bằng Vitest có thể tập trung vào đầu ra công khai thay vì kiểm tra tên biến nội bộ:

~~~ts
import { describe, expect, it } from "vitest";
import { getOrderResponse } from "./orders";

describe("getOrderResponse", () => {
  it("giữ nguyên cấu trúc và tên khóa JSON công khai", () => {
    const response = getOrderResponse("ORD-7");

    expect(response).toStrictEqual({
      orderId: "ORD-7",
      customerId: "CUS-12",
      totalVnd: 250_000,
    });
    expect(response).not.toHaveProperty("buyerId");
  });

  it("giữ nguyên kết quả khi không tìm được đơn", () => {
    expect(getOrderResponse("ORD-missing")).toBeNull();
  });
});
~~~

Ở hệ thống thật, bổ sung test tại **HTTP boundary**: status code, content type, JSON sau serialization, authorization, trường vắng mặt/null và lỗi nếu những yếu tố đó thuộc hợp đồng. Test vào một hàm ánh xạ không đủ để chứng minh toàn API không thay đổi.

### Vì sao không tự động đổi cả JSON sang buyerId?

Đó có thể là một cải thiện hợp lý trong **thiết kế API mới**, nhưng là một thay đổi hợp đồng. Cần có quyết định sản phẩm, kế hoạch chuyển consumer và chiến lược tương thích (chẳng hạn bổ sung trường mới trong giai đoạn chuyển tiếp hoặc mở API version mới). Nên ghi nhận nó thành thay đổi riêng với test cho cả các phiên bản đang được hỗ trợ, thay vì che giấu trong PR “refactor đổi tên”.

## 5. Tên cấu hình và biến môi trường: hợp đồng với triển khai

Biến môi trường thường được đọc bằng chuỗi. Ví dụ một ứng dụng đang sử dụng:

~~~ts
const paymentGatewayUrl = process.env.PAYMENT_ENDPOINT;
if (!paymentGatewayUrl) {
  throw new Error("PAYMENT_ENDPOINT is required");
}
~~~

Nếu chỉ thấy **PAYMENT_ENDPOINT** là một tên chưa rõ và đổi thành **PAYMENT_GATEWAY_URL** trong code, compiler không thể biết hệ thống triển khai vẫn đang cung cấp khóa cũ. Dịch vụ có thể lỗi khi khởi động, hoặc tệ hơn: chạy với giá trị mặc định không phù hợp.

### Trường hợp chỉ cần tên biến nội bộ rõ hơn

Giữ khóa cấu hình bên ngoài và đổi tên biến:

~~~ts
const gatewayBaseUrl = process.env.PAYMENT_ENDPOINT;
if (!gatewayBaseUrl) {
  throw new Error("PAYMENT_ENDPOINT is required");
}
~~~

Đây là thay đổi tên nội bộ; bên triển khai vẫn dùng cấu hình cũ. Nếu tên khóa bên ngoài cũng cần đổi, đó là một **đợt chuyển hợp đồng cấu hình** có kế hoạch.

### Trường hợp phải chuyển sang khóa cấu hình mới

Một chiến lược chuyển tiếp đơn giản là hỗ trợ cả khóa mới lẫn cũ và phát hiện khi chúng mâu thuẫn:

~~~ts
export function resolveGatewayUrl(
  env: Record<string, string | undefined>
): string {
  const newer = env.PAYMENT_GATEWAY_URL;
  const legacy = env.PAYMENT_ENDPOINT;

  if (newer && legacy && newer !== legacy) {
    throw new Error("Conflicting payment gateway configuration");
  }

  const url = newer || legacy;
  if (!url) {
    throw new Error("Payment gateway URL is required");
  }
  return url;
}
~~~

Đây là **ví dụ chính sách chuyển tiếp mới**, không phải refactoring thuần túy của mã cũ: nay có thêm khóa cấu hình được chấp nhận và có quy tắc xử lý khi cả hai được đặt. Ở hệ thống thật phải chốt rõ cách xử lý giá trị rỗng, khoảng trắng, ưu tiên khóa khi xung đột, cách báo lỗi và lịch loại bỏ alias; không được mặc định lựa chọn của ví dụ là chính sách phù hợp cho mọi dự án.

| Khóa cũ | Khóa mới | Kỳ vọng theo ví dụ |
| --- | --- | --- |
| URL A | Không có | Dùng URL A để giữ triển khai cũ |
| Không có | URL B | Dùng URL B |
| URL A | URL A | Dùng URL A |
| URL A | URL B, khác A | Báo lỗi cấu hình mâu thuẫn |
| Không có | Không có | Báo thiếu cấu hình |

Quy trình triển khai có thể là: phát hành mã hỗ trợ cả hai khóa → cập nhật hạ tầng, secret và tài liệu triển khai → quan sát còn sử dụng khóa cũ hay không → thông báo hạn cuối → chỉ bỏ khóa cũ khi các môi trường đang được hỗ trợ đều đã chuyển. Nếu triển khai kiểu rolling update, trong giai đoạn giao nhau cả phiên bản cũ lẫn phiên bản mới cần đọc được cấu hình phù hợp.

Không nên in giá trị secret hoặc URL nhạy cảm vào log khi phát hiện cấu hình cũ. Nên dùng thông báo trạng thái đủ để vận hành xác định khóa đang được sử dụng mà không làm lộ dữ liệu.

## 6. Reflection, annotation và các tên chỉ được tra cứu lúc chạy

Một compiler thường bắt được lời gọi trực tiếp đến phương thức đã bị đổi tên. Nhưng **reflection** thường dùng chuỗi để tìm phương thức, trường hoặc lớp. Trong Java, ví dụ:

~~~java
public final class ReportJob {
    public void execute() {
        // Tạo báo cáo
    }
}

// Một hệ thống điều phối tìm tên phương thức lúc chạy:
ReportJob.class.getMethod("execute");
~~~

Nếu đổi **execute()** thành **generateReport()** nhưng chuỗi truyền cho **getMethod** vẫn là **"execute"**, đoạn mã tra cứu vẫn có thể biên dịch nhưng ném **NoSuchMethodException** khi chạy. Tệ hơn, chuỗi này có thể đến từ cấu hình hoặc một plugin bên ngoài nên không nằm trong kết quả tìm kiếm source.

Trong trường hợp caller cũ còn cần tên **execute**, có thể giữ phương thức cũ để chuyển tiếp:

~~~java
public final class ReportJob {
    @Deprecated
    public void execute() {
        generateReport();
    }

    public void generateReport() {
        // Logic tạo báo cáo trước đây của execute()
    }
}
~~~

Phương thức chuyển tiếp giúp các caller trực tiếp và lookup theo tên cũ vẫn tìm được phương thức, miễn chữ ký, quyền truy cập, hành vi và những ràng buộc khác được giữ nguyên. **Không nên coi wrapper là luôn bảo đảm tương thích hoàn toàn**: framework có thể xét annotation, visibility, overload, phương thức khai báo tại chính lớp, giao dịch proxy hoặc metadata khác. Cần test theo **đúng cơ chế runtime** của hệ thống.

### Annotation và serialization

Một số framework cho phép tách tên thuộc tính bên trong khỏi tên trên đường truyền. Chẳng hạn, trong Java sử dụng Jackson, một dạng ánh xạ minh họa là:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public final class OrderResponse {
    @JsonProperty("customerId")
    public String buyerId;
}
~~~

Ở trường hợp field này được Jackson xử lý theo cấu hình thông thường, chuỗi JSON vẫn có khóa **customerId** dù tên field Java là **buyerId**. Tuy nhiên, nếu lớp cũng là API Java công khai, việc đổi field có thể phá những mã khác truy cập trực tiếp tới field cũ. Annotation chỉ bảo vệ **hợp đồng JSON đang được cấu hình**, không tự bảo vệ mọi dạng tương thích.

Các nơi cần điều tra khi ứng dụng dùng reflection hoặc metadata động:

- Tên class/method/field trong chuỗi, file cấu hình, bảng ánh xạ hoặc tài liệu plugin.
- Annotation ánh xạ JSON, HTTP route, database entity, job scheduler, dependency injection và event handler.
- Quy tắc framework tự suy ra tên mặc định từ class, bean, property, method hoặc convention của thư mục.
- Những công cụ có thể sinh mã từ schema, hoặc ánh xạ tên dựa trên reflection lúc chạy.
- Cơ chế binary/public ABI, nơi đổi tên một symbol có thể phá consumer đã build từ phiên bản cũ.

Một cách giảm rủi ro về lâu dài là khai báo **định danh ổn định** tại biên (route, event type, plugin ID, serialized name) và không tự suy ra tên công khai từ tên class/method nội bộ. Nhưng đưa thêm định danh mới cũng là một thay đổi thiết kế cần review; không nên tự động coi mọi abstraction mới là cần thiết.

## 7. Cơ sở dữ liệu, event và hệ thống chạy không đồng bộ

Tên cột SQL, trường trong sự kiện, topic của message broker hoặc key của cache có thể là hợp đồng giữa nhiều phiên bản dịch vụ. Đổi tên trực tiếp có thể khiến:

- Bản ứng dụng cũ còn chạy truy vấn bằng tên cột cũ và lỗi sau khi migration.
- Event producer mới phát trường **buyerId**, trong khi consumer cũ vẫn chỉ đọc **customerId**.
- Job nền xử lý lại thông điệp được lưu từ trước theo schema cũ.
- Hệ thống analytics hoặc báo cáo vẫn tham chiếu trường cũ và trả kết quả thiếu dữ liệu.

Với thay đổi schema cần tương thích trong thời gian chuyển tiếp, có thể áp dụng mẫu **expand → migrate → contract**:

1. **Expand:** bổ sung khả năng đọc/ghi theo cấu trúc mới mà những phiên bản hiện được hỗ trợ vẫn hoạt động; ví dụ thêm cột mới hoặc mapper tại biên.
2. **Migrate:** chuyển dữ liệu, producer, consumer và cấu hình từng đợt, kiểm tra kết quả và các trường hợp chạy đồng thời; nếu cần đồng bộ hai biểu diễn phải quy định rõ một nguồn chân lý.
3. **Contract:** chỉ loại bỏ tên cũ sau khi xác nhận không còn consumer hoặc dữ liệu lịch sử bắt buộc dùng tên đó.

Đây là **quy trình quản lý thay đổi hợp đồng**; không nhất thiết phải thực hiện nếu chỉ đổi một tên biến private. Việc thêm cột hoặc phát song song hai trường có thể có chi phí và rủi ro riêng. Cần căn cứ vào số phiên bản cùng tồn tại, khả năng rollback và hợp đồng cụ thể của hệ thống.

## 8. Quy trình đổi tên an toàn, có thể kiểm chứng

### Bước 1 — Nêu vấn đề cần giải quyết

Ghi nhận tên hiện tại dẫn đến hiểu nhầm nào: sai miền nghiệp vụ, thiếu đơn vị, tên hành động không đúng hay che giấu trách nhiệm. Ví dụ: **customerId** trong miền thanh toán thực tế là mã người mua, khiến người đọc nhầm với mã người nhận hóa đơn.

Đặt giả thuyết: đổi thành **buyerId** sẽ làm rõ ý định trong lớp miền, giảm sai sót khi sửa quy tắc. Tìm bằng chứng trong yêu cầu nghiệp vụ, cách dùng thuộc tính và lỗi đã gặp; không đổi chỉ vì sở thích từ ngữ.

### Bước 2 — Xác định biên và phân loại tên

Kiểm tra tên có được export, serialize, ghi DB, đặt trong env/config, tra cứu runtime hoặc tham chiếu ngoài repository không. Phân biệt tên **nội bộ có thể thay đổi** với định danh **consumer đang phụ thuộc**.

Lập danh sách nguồn tham chiếu: nơi khai báo, import, tên chuỗi, schema, test hợp đồng, deployment config, tài liệu đối tác và dữ liệu lịch sử. Tìm kiếm văn bản hỗ trợ phát hiện chuỗi, nhưng không thay thế việc kiểm tra cấu hình sinh động và consumer bên ngoài.

### Bước 3 — Chọn chiến lược cụ thể

| Tình huống đã xác minh | Chiến lược phù hợp | Kiểm tra quan trọng |
| --- | --- | --- |
| Tên chỉ dùng nội bộ, tham chiếu tĩnh | Dùng Rename Symbol có hiểu ngữ nghĩa trong IDE | Compiler/type-check, test liên quan, diff tránh đổi nhầm từ trùng tên |
| Nội bộ muốn tên mới, JSON công khai phải giữ | Ánh xạ tại adapter/serializer, giữ tên wire cũ | Contract test giá trị, tên khóa, lỗi và serialization |
| API public cần đổi tên | Adapter/deprecation, phiên bản hoặc kế hoạch migration consumer | API và library compatibility; client cũ và mới |
| Khóa cấu hình phải đổi | Giai đoạn chấp nhận khóa cũ/mới, giải quyết xung đột, lịch loại bỏ | Test ma trận cấu hình và thử nghiệm deployment |
| Reflection hoặc framework dùng tên theo quy ước | Giữ tên runtime cũ qua wrapper/annotation/ID hoặc chuyển metadata cùng consumer | Integration test thực sự chạy reflection, plugin hay framework |
| Database/event có phiên bản chạy song song | Migration theo giai đoạn, tương thích schema | Test producer–consumer, dữ liệu cũ, rollback và quan sát runtime |

### Bước 4 — Thiết lập đường cơ sở hành vi

Với một thao tác đổi tên thuần nội bộ, thường chỉ cần test hiện có phù hợp với rủi ro. Với tên tại biên, hãy bổ sung test trước khi sửa: schema JSON, giá trị mặc định, lỗi, cấu hình khởi động, khả năng lookup runtime và các consumer còn hỗ trợ.

**Test xanh không chứng minh tất cả caller đều an toàn.** Có thể vẫn có mobile client cũ, dịch vụ ngoài repository hoặc cấu hình của môi trường triển khai mà bộ test không nhìn thấy.

### Bước 5 — Đổi từng lớp, không trộn nhiều mục tiêu

Thực hiện Rename Symbol và cập nhật các tham chiếu tĩnh. Nếu có biên công khai, dùng adapter hoặc alias để giữ hợp đồng. Tránh đồng thời đổi ý nghĩa nghiệp vụ, chuẩn hóa lỗi, chuyển thuật toán và đổi định dạng dữ liệu; những thay đổi đó cần được mô tả và test riêng.

Ở những hệ thống có nhiều phiên bản, thay đổi phải tương thích trong **khoảng thời gian chuyển tiếp**, không chỉ tương thích với phiên bản mới nhất.

### Bước 6 — Kiểm tra và theo dõi

Chạy type-check và test phù hợp; kiểm thử end-to-end tại biên quan trọng, cấu hình khởi động và lookup runtime. Khi triển khai, theo dõi các chỉ báo như lỗi không tìm thấy cấu hình, lỗi schema, số lần sử dụng API/khóa cũ, lỗi reflection, lỗi xử lý event và tỷ lệ lỗi theo phiên bản.

Chỉ loại bỏ alias hoặc wrapper khi đã có bằng chứng về consumer cần hỗ trợ và kế hoạch deprecation phù hợp. **Việc còn giữ một tên cũ tại biên có thể là quyết định thiết kế đúng**, ngay cả khi tên nội bộ đã cải thiện.

## 9. Bẫy thường gặp

**Đổi mọi chuỗi có cùng chữ bằng Replace All.** Một từ có thể xuất hiện trong tài liệu, mã nghiệp vụ khác hoặc tên hợp đồng độc lập. Thay thế văn bản diện rộng có thể vô tình đổi cả những nơi không liên quan.

**Chỉ tin vào compiler.** Reflection, JSON, CLI flags, biến môi trường, event type và cột SQL thường được phân giải tại runtime. Một dự án build thành công vẫn có thể lỗi khi tích hợp hoặc triển khai.

**Lầm tưởng annotation giải quyết mọi tương thích.** Annotation giữ tên JSON nhưng không tự giữ binary API, đường dẫn HTTP, tên bean hay tên schema khi framework khác nhau.

**Xóa tên cũ ngay khi consumer mới chạy đúng.** Phiên bản app chưa cập nhật, worker đang xử lý lại thông điệp hoặc dữ liệu lưu từ trước có thể vẫn dùng tên cũ.

**Giữ alias vô thời hạn mà không quản lý.** Nhiều tên cùng nghĩa có thể gây nhầm lẫn. Nên xác định tên chuẩn, lý do phải giữ alias, chủ sở hữu và điều kiện xem xét loại bỏ; nếu hợp đồng bắt buộc duy trì vô thời hạn, ghi rõ điều đó.

**Đổi tên để che giấu mùi thiết kế.** Đổi **GodService** thành **Coordinator** không làm lớp ít trách nhiệm hơn; đổi **handle()** thành **handleBillingAndInventory()** cũng không xử lý Shotgun Surgery. Cần dựa vào dấu hiệu, test và chỉ số để xác định vấn đề gốc.

## 10. Bài tập tình huống

### Tình huống A — Tên DTO công khai

Một API trả khóa **isVip**, nhưng trong miền nghiệp vụ mới, quyền ưu đãi áp dụng cho cả thành viên hạng khác. Nhóm muốn đổi **isVip** thành **isDiscountEligible** trong code và JSON ngay cùng lúc.

**Câu hỏi:** Phần nào có thể là refactoring, phần nào là thay đổi hợp đồng? Bạn cần kiểm tra các consumer nào?

**Gợi ý:** Có thể đổi tên biến/logic nội bộ để diễn đạt đúng chính sách nếu hành vi không đổi; tên JSON hiện có là hợp đồng nếu client đang đọc. Khảo sát API documentation, mobile/web client, đối tác và test tích hợp. Nếu chính sách ưu đãi cũng thay đổi, phải xử lý như thay đổi nghiệp vụ riêng.

### Tình huống B — Tên tác vụ được cấu hình

Scheduler lưu tên phương thức **runNightlyReport** trong database. Nhóm đổi phương thức Java thành **generateNightlyReport** và các unit test vẫn xanh, nhưng job đêm không còn chạy.

**Câu hỏi:** Vì sao refactoring thất bại và có hai cách giảm rủi ro nào?

**Gợi ý:** Tên cũ là một định danh runtime, không chỉ là symbol trong source. Có thể giữ wrapper với tên cũ cho scheduler hiện tại; hoặc chuyển metadata và toàn bộ scheduler theo chiến lược tương thích trước khi bỏ tên cũ. Test cần thực sự truy vấn cấu hình và chạy lookup.

### Tình huống C — Khóa cấu hình của nhiều môi trường

Ứng dụng có **REDIS_URL** trong các môi trường development, staging, production. Nhóm muốn đổi thành **CACHE_URL** để tránh gắn mã vào một công nghệ.

**Câu hỏi:** Tại sao đây chưa chắc là một Rename Symbol thuần túy? Điều kiện nào cho phép xóa tên cũ?

**Gợi ý:** Đây là khóa bên ngoài mà môi trường triển khai cung cấp. Cần kiểm tra secret manager, deployment manifest, container runtime, CI và phiên bản ứng dụng đang chạy. Có thể dùng alias tạm; chỉ bỏ khi các môi trường cần hỗ trợ đã chuyển, các phiên bản chạy song song tương thích và có kế hoạch rollback.

### Tình huống D — Duplicate Code và ý định

Hai phương thức **calculateRetailFee** và **calculateWholesaleFee** hiện có công thức giống nhau. Một lập trình viên đổi cả hai thành **calculateFee** rồi gom mã.

**Câu hỏi:** Điều gì cần được kiểm chứng trước khi hợp nhất?

**Gợi ý:** Xác minh hai phương thức có cùng chính sách, chủ sở hữu và lịch thay đổi không; kiểm tra trường hợp biên và hợp đồng của từng caller. Nếu hai biểu phí chỉ tình cờ giống nhau, hợp nhất có thể tạo phụ thuộc không mong muốn. Đổi tên không thay thế việc chẩn đoán Duplicate Code.

## 11. Checklist trước khi duyệt một pull request đổi tên

1. **Ý định:** Tên mới chính xác hơn ở đâu? Có dữ liệu hoặc lý do nghiệp vụ chứng minh không?
2. **Phạm vi:** Tên là private, exported/public, wire key, schema, config hay định danh runtime?
3. **Caller:** Những thành phần nào đang sử dụng tên cũ, kể cả bên ngoài repository và phiên bản cũ?
4. **Hợp đồng:** Có đổi đầu vào, đầu ra, lỗi, side effect, thứ tự, dữ liệu lưu hay đường dẫn tích hợp không?
5. **Chiến lược:** Có cần mapping, annotation, wrapper, alias hoặc version mới không? Khi nào loại bỏ được tên cũ?
6. **Kiểm thử:** Đã kiểm tra compile-time, schema, cấu hình, reflection và compatibility ở biên thực tế chưa?
7. **Triển khai:** Các phiên bản đang chạy song song, dữ liệu lịch sử và rollback có được hỗ trợ không?
8. **Phạm vi thay đổi:** PR có vô tình trộn đổi tên với đổi nghiệp vụ hoặc tái cấu trúc trách nhiệm lớn không?

## Ghi nhớ

- **Tên gọi diễn đạt ý định và trách nhiệm**, nhưng một tên xuất hiện ở biên có thể đã trở thành **hợp đồng** với caller hoặc môi trường triển khai.
- **Rename Symbol chỉ giải quyết tốt các tham chiếu tĩnh mà công cụ biết**; cấu hình, serialization, reflection, event và hệ thống ngoài repository cần được điều tra riêng.
- **Giữ tên cũ tại biên và dùng tên mới bên trong** thường là giải pháp hợp lý khi mục tiêu chỉ là tăng tính rõ ràng mà vẫn cần tương thích.
- **Đổi khóa public, cấu hình hoặc schema** phải có chiến lược chuyển tiếp, test hợp đồng và phối hợp consumer; không nên gọi chung là refactoring thuần túy nếu hành vi ngoài thay đổi.
- **Code smell là tín hiệu để kiểm chứng**, không phải lý do để đổi tên hoặc gom mã máy móc. Ngữ cảnh, test, lịch sử thay đổi và chỉ số giúp chọn phép refactoring giải quyết đúng vấn đề bảo trì.
