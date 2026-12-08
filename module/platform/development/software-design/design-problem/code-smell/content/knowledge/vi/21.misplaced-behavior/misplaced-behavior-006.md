# Giữ đóng gói và hạn chế phụ thuộc mới trong quá trình chuyển

Một phương thức trong **CheckoutService** lấy dữ liệu thẻ quà tặng (**GiftCard**), kiểm tra trạng thái, so sánh số dư, tự trừ tiền rồi ghi bản ghi mới. Phương thức này đọc nhiều trường thuộc GiftCard hơn là sử dụng dữ liệu do CheckoutService sở hữu. Reviewer đề xuất **Move Method**: chuyển phần trừ số dư về GiftCard để đối tượng tự bảo vệ bất biến của mình.

Đó có thể là refactoring đúng. Nhưng nếu chuyển **nguyên cả phương thức** vào GiftCard, bao gồm gọi database, kiểm tra quyền truy cập, phát sự kiện và gửi email, GiftCard sẽ phải phụ thuộc vào repository, SDK thông báo, hạ tầng hoặc những chính sách nằm ngoài phạm vi của nó. Lớp có thêm hành vi nhưng **đóng gói có thể kém hơn, hướng phụ thuộc trở nên rối và khả năng kiểm thử giảm**.

Bài học thuộc chương **Hành vi đặt sai chỗ** của module Code Smell. Trọng tâm là **giữ đóng gói và hạn chế phụ thuộc mới trong quá trình chuyển hành vi**: làm thế nào xác định đúng phần nên chuyển, không mở rộng giao diện dữ liệu vô tội vạ, không tạo vòng phụ thuộc, không kéo I/O vào lớp miền, và kiểm tra thay đổi bằng test, lịch sử và sơ đồ phụ thuộc. Ta sử dụng một ví dụ TypeScript xuyên suốt, sau đó áp dụng các tiêu chí tương tự cho những tình huống khác như pricing, notification và trình bày dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Nhận diện **Misplaced Behavior** qua nơi phương thức đọc dữ liệu, chủ sở hữu bất biến, nguyên nhân thay đổi và mối liên hệ với **Feature Envy**.
2. Phân biệt **hành vi nội tại của dữ liệu** với **điều phối use case**, **chính sách phụ thuộc ngữ cảnh**, **mapping** và **I/O**.
3. Thực hiện Move Method/Extract Function mà vẫn **giữ trạng thái private**, duy trì bất biến và hạn chế lộ getter/setter hoặc object mutable.
4. Đánh giá các **phụ thuộc mới**, đặc biệt khi hành vi được chuyển qua ranh giới domain–application–infrastructure.
5. Chọn giải pháp phù hợp: method trên đối tượng, hàm thuần thuộc module miền, policy riêng, parameter object hoặc giữ nguyên phương thức tại vị trí cũ.
6. Kiểm thử hành vi, lỗi, số dư, trạng thái trước–sau, cập nhật đồng thời và khả năng tương thích trước khi kết luận refactoring an toàn.

## 1. “Đặt sai chỗ” được xác định theo trách nhiệm, không theo vị trí cú pháp

Một phương thức được xem là ứng viên **Misplaced Behavior** khi nó quyết định những điều **thuộc trách nhiệm của một khái niệm khác**, khiến việc thay đổi hoặc bảo vệ quy tắc của khái niệm ấy trở nên khó khăn. Một dấu hiệu thường gặp là **Feature Envy**: phương thức đọc nhiều dữ liệu của đối tượng khác, rồi dùng chúng để thực hiện logic.

Ví dụ, CheckoutService tự biết:

- GiftCard chỉ được dùng khi ở trạng thái **ACTIVE**.
- Số tiền đổi phải **nguyên dương**.
- Số tiền đổi không được vượt **remainingVnd**.
- Phiên bản GiftCard phải tăng khi thay đổi số dư.

Nếu các quy tắc đó còn được viết ở màn hình quản trị và job xử lý đơn, một thay đổi trong chính sách thẻ có thể yêu cầu sửa nhiều nơi. **Quy tắc nội tại của GiftCard không có một chủ sở hữu rõ ràng.**

Tuy nhiên, không được kết luận “phương thức đọc nhiều trường của X thì phải chuyển vào X” một cách máy móc. Một **serializer** đọc nhiều trường để tạo JSON, một **presenter** đọc dữ liệu để vẽ giao diện, hoặc một **application service** phối hợp nhiều đối tượng là những trách nhiệm có thể hợp lý ở bên ngoài đối tượng dữ liệu.

### 1.1. Bốn loại hành vi cần phân biệt

| Loại hành vi | Ví dụ | Nơi sở hữu có thể phù hợp |
| --- | --- | --- |
| **Bất biến/biến đổi nội tại** | Trừ số dư GiftCard nhưng không cho âm. | GiftCard hoặc module domain của GiftCard. |
| **Điều phối use case** | Tải thẻ, kiểm tra quyền, trừ số dư, ghi dữ liệu, trả kết quả. | Application service/use case. |
| **Chính sách liên quan nhiều khái niệm** | Xác định đơn hàng nào được áp dụng GiftCard theo chiến dịch và rủi ro. | Domain policy/service có đầu vào hoặc dependency thích hợp. |
| **Tích hợp/trình bày** | Ánh xạ DB row, gọi payment SDK, serialize JSON, tạo email. | Repository/adapter/presenter/application boundary. |

Một phương thức có thể **trộn nhiều loại**. Trường hợp đó, giải pháp không nhất thiết là “Move nguyên phương thức”; thường phải **Extract phần nội tại** trước rồi mới chuyển phần ấy đến đúng chủ sở hữu.

### 1.2. Câu hỏi chẩn đoán trước khi di chuyển

1. **Ai sở hữu dữ liệu và bất biến?** Nếu dữ liệu bị sửa sai, thành phần nào cần có khả năng ngăn điều đó?
2. **Ai có lý do thay đổi?** Quy tắc thuộc sản phẩm, tổ chức thanh toán, giao thức API, hay cấu hình bên ngoài?
3. **Phương thức cần những dependency nào?** Chỉ giá trị của đối tượng, hay còn repository, đồng hồ, user identity, network và logger?
4. **Đích chuyển có ở cùng tầng trừu tượng không?** Hành vi miền có kéo một SDK cơ sở dữ liệu vào domain không?
5. **Việc chuyển có làm lộ trạng thái private?** Có cần thêm setter, mảng public hoặc trả tham chiếu mutable để code vẫn chạy?
6. **Có bằng chứng về lợi ích bảo trì?** Số nơi lặp quy tắc, lỗi hồi quy, điểm sửa hoặc độ khó test có được cải thiện không?

**Nguyên tắc cốt lõi:** chuyển phần có **cùng trách nhiệm và lý do thay đổi**, không chuyển cả khối chỉ vì nó đang gọi nhiều getter.

## 2. Đóng gói thực chất bảo vệ điều gì?

**Encapsulation (đóng gói)** không chỉ là gắn từ khóa **private**. Nó có nghĩa là các thành phần khác **không được tự ý thay đổi trạng thái theo cách phá bất biến**, và không phải hiểu chi tiết nội bộ để làm việc đúng.

Một lớp được coi là đóng gói tốt hơn khi:

- Trạng thái quan trọng chỉ được thay qua **thao tác có ngữ nghĩa**, không qua setter chung chung.
- Các điều kiện trước và sau thao tác được kiểm tra ở **một nơi có thẩm quyền**.
- API công khai cung cấp **điều cần biết**, không phơi ra toàn bộ đồ thị dữ liệu để caller tự quyết.
- Mọi thay đổi được phép giữ các bất biến đã xác nhận.
- Những chi tiết có thể thay đổi như biểu diễn lưu trữ, cache nội bộ hoặc thuật toán không buộc caller đổi theo.

### 2.1. Getter không tự gây hại; khả năng sửa tùy ý mới đáng ngại

~~~typescript
type GiftCardRecord = {
  cardId: string;
  status: "ACTIVE" | "BLOCKED";
  remainingVnd: number;
  version: number;
};

function redeemByMutatingRecord(
  record: GiftCardRecord,
  amountVnd: number
): void {
  record.remainingVnd -= amountVnd;
  record.version += 1;
}
~~~

Đoạn code trên không bảo vệ số tiền đổi, trạng thái thẻ, số dư không âm hoặc version an toàn. Bất kỳ caller nào cũng có thể gán **remainingVnd = -1000** nếu giữ tham chiếu mutable đến record.

Trái lại, một **getRemainingVnd()** hoặc snapshot chỉ đọc để hiển thị có thể hoàn toàn hợp lý. Đọc dữ liệu phục vụ giao diện không đồng nghĩa quyền quyết định có được trừ số dư hay không. Cần phân biệt **quyền quan sát** với **quyền thay đổi**.

### 2.2. Bẫy khi Move Method: tạo setter để phần cũ vẫn hoạt động

~~~typescript
// Không nên biến việc bảo vệ bất biến thành setter công khai.
class GiftCardWithUnsafeSetter {
  constructor(public remainingVnd: number) {}

  setRemainingVnd(value: number): void {
    this.remainingVnd = value;
  }
}
~~~

Nếu chuyển logic kiểm tra từ CheckoutService sang một helper khác nhưng để **setRemainingVnd(-1000)** vẫn hợp lệ, hành vi đã “được chuyển chỗ” về mặt file mà **quy tắc vẫn bị bypass**.

Một method có ý nghĩa như **redeem(amountVnd)** phải thực thi điều kiện nghiệp vụ rồi tạo trạng thái hợp lệ. Không cần công bố setter tổng quát cho thuộc tính số dư.

## 3. Ca xuyên suốt: quy tắc đổi tiền của thẻ quà tặng

Giả định của ví dụ:

- **GiftCard** có định danh **cardId**, trạng thái **ACTIVE** hoặc **BLOCKED**, số dư **remainingVnd**, số phiên bản **version**.
- **remainingVnd** là số nguyên an toàn không âm, đơn vị VND.
- Chỉ thẻ **ACTIVE** được đổi tiền.
- **amountVnd** phải là số nguyên an toàn lớn hơn 0, không được vượt số dư hiện tại.
- Một lần đổi thành công làm giảm số dư và tăng version lên một đơn vị.
- Nếu điều kiện không đạt, thao tác báo lỗi và **không trả ra trạng thái mới**.
- Phân quyền người dùng, kiểm tra chiến dịch, lưu cơ sở dữ liệu và gửi biên nhận thuộc các trách nhiệm **khác**.

Các quy tắc này là **giả định học tập**, không phải đặc tả của một sản phẩm thẻ quà tặng thực tế. Ví dụ cố ý dùng số nguyên VND để làm rõ bất biến; hệ thống tiền tệ có nhiều loại tiền có thể cần kiểu Money và xử lý làm tròn riêng.

### 3.1. Một service đang làm quá nhiều việc

Trong phiên bản trước, CheckoutService vừa điều phối vừa biết cách cập nhật số dư:

~~~typescript
type GiftCardStatus = "ACTIVE" | "BLOCKED";

type GiftCardSnapshot = Readonly<{
  cardId: string;
  status: GiftCardStatus;
  remainingVnd: number;
  version: number;
}>;

class CheckoutServiceBefore {
  redeemCardState(
    current: GiftCardSnapshot,
    amountVnd: number
  ): GiftCardSnapshot {
    if (!Number.isSafeInteger(amountVnd) ||
        amountVnd <= 0) {
      throw new RangeError("INVALID_REDEMPTION_AMOUNT");
    }

    if (current.status !== "ACTIVE") {
      throw new Error("GIFT_CARD_INACTIVE");
    }

    if (current.remainingVnd < amountVnd) {
      throw new Error("INSUFFICIENT_GIFT_CARD_BALANCE");
    }

    const nextVersion = current.version + 1;
    if (!Number.isSafeInteger(nextVersion)) {
      throw new RangeError("GIFT_CARD_VERSION_OVERFLOW");
    }

    return {
      ...current,
      remainingVnd: current.remainingVnd - amountVnd,
      version: nextVersion
    };
  }
}
~~~

Phương thức trên có tính toán thuần và **không trực tiếp sửa** current, nhưng nó nằm trong lớp dành cho checkout và thực thi một **bất biến đặc thù của GiftCard**. Những chỗ đổi thẻ ngoài checkout (chẳng hạn luồng chăm sóc khách hàng hoặc đặt đơn qua đối tác) có thể phải lặp quy tắc.

Điều đáng sửa **không phải** vì service có một câu lệnh **if**. Dấu hiệu là **chủ sở hữu của hành vi trừ số dư không khớp với chủ sở hữu dữ liệu và bất biến**.

### 3.2. Lập bảng điều kiện trước–sau

| Tình huống | Kết quả hợp đồng minh họa | Có thay số dư/version không? |
| --- | --- | --- |
| amountVnd là 0, âm, phân số hoặc NaN | RangeError: **INVALID_REDEMPTION_AMOUNT** | Không |
| Thẻ BLOCKED với amount hợp lệ | Error: **GIFT_CARD_INACTIVE** | Không |
| ACTIVE nhưng amount lớn hơn remainingVnd | Error: **INSUFFICIENT_GIFT_CARD_BALANCE** | Không |
| ACTIVE, số dư 50.000, đổi 12.000, version 3 | Số dư mới **38.000**, version **4** | Có, ở trạng thái mới |
| ACTIVE, đổi đúng số dư | Số dư mới **0**, version tăng 1 | Có |
| Version đã ở Number.MAX_SAFE_INTEGER | RangeError: **GIFT_CARD_VERSION_OVERFLOW** | Không |

Với một refactoring giữ hành vi, các kết quả này là **lưới an toàn**, kể cả thứ tự ưu tiên lỗi đã được xác nhận: amount không hợp lệ được từ chối trước khi kiểm tra trạng thái thẻ. Nếu trước đây hệ thống xử lý thứ tự lỗi khác, thay đổi cần được ghi rõ chứ không nên coi là chi tiết vô nghĩa khi nó thuộc hợp đồng công khai.

## 4. Không di chuyển nguyên use case: tách phần nội tại trước

Hãy hình dung CheckoutService thực tế còn làm:

~~~text
1. Xác thực người gọi được dùng thẻ.
2. Tải GiftCard từ repository.
3. Kiểm tra số tiền đổi và trừ số dư.
4. Ghi thay đổi có kiểm soát đồng thời.
5. Ghi audit / tạo sự kiện.
6. Gửi thông báo hoặc biên nhận.
~~~

Chỉ **bước 3** rõ ràng là hành vi nội tại liên quan trực tiếp đến số dư và trạng thái GiftCard. Các bước còn lại không nên chuyển toàn bộ vào lớp GiftCard.

Nếu một phương thức ở service trộn các bước, có thể áp dụng theo thứ tự:

1. **Extract Function/Method** cho phép biến đổi số dư thuần.
2. Đưa phép biến đổi vào **GiftCard** hoặc module miền có chủ sở hữu rõ.
3. Giữ use case ở tầng ứng dụng để phối hợp xác thực, repository và tác dụng phụ.
4. Bảo vệ việc ghi bền vững và điều kiện đồng thời ở repository/transaction.

Cách chia này khác với việc cắt-dán toàn bộ phương thức sang một file khác. Nó làm rõ **phần nào có lý do thay đổi cùng dữ liệu** và **phần nào thay đổi cùng quy trình tích hợp**.

## 5. Sau refactoring: GiftCard tự bảo vệ biến đổi số dư

Ta dùng một đối tượng miền bất biến: **redeem(amountVnd)** trả về GiftCard mới, không sửa instance đầu vào. Lựa chọn bất biến giúp minh họa việc giữ snapshot trước–sau; hệ thống thực có thể dùng đối tượng mutable với trường private và method bảo vệ bất biến nếu phù hợp.

### 5.1. Type và ranh giới tạo trạng thái

~~~typescript
class GiftCard {
  private constructor(
    private readonly data: GiftCardSnapshot
  ) {}

  static fromSnapshot(
    snapshot: GiftCardSnapshot
  ): GiftCard {
    if (
      typeof snapshot.cardId !== "string" ||
      snapshot.cardId.trim() === ""
    ) {
      throw new Error("INVALID_GIFT_CARD_ID");
    }

    if (
      snapshot.status !== "ACTIVE" &&
      snapshot.status !== "BLOCKED"
    ) {
      throw new Error("INVALID_GIFT_CARD_STATUS");
    }

    if (
      !Number.isSafeInteger(snapshot.remainingVnd) ||
      snapshot.remainingVnd < 0
    ) {
      throw new RangeError("INVALID_GIFT_CARD_BALANCE");
    }

    if (
      !Number.isSafeInteger(snapshot.version) ||
      snapshot.version < 0
    ) {
      throw new RangeError("INVALID_GIFT_CARD_VERSION");
    }

    // Sao chép để tránh giữ tham chiếu mutable từ caller.
    return new GiftCard(
      Object.freeze({ ...snapshot })
    );
  }

  get cardId(): string {
    return this.data.cardId;
  }

  get remainingVnd(): number {
    return this.data.remainingVnd;
  }

  get version(): number {
    return this.data.version;
  }

  redeem(amountVnd: number): GiftCard {
    if (
      !Number.isSafeInteger(amountVnd) ||
      amountVnd <= 0
    ) {
      throw new RangeError("INVALID_REDEMPTION_AMOUNT");
    }

    if (this.data.status !== "ACTIVE") {
      throw new Error("GIFT_CARD_INACTIVE");
    }

    if (this.data.remainingVnd < amountVnd) {
      throw new Error("INSUFFICIENT_GIFT_CARD_BALANCE");
    }

    const nextVersion = this.data.version + 1;
    if (!Number.isSafeInteger(nextVersion)) {
      throw new RangeError("GIFT_CARD_VERSION_OVERFLOW");
    }

    return GiftCard.fromSnapshot({
      cardId: this.data.cardId,
      status: this.data.status,
      remainingVnd: this.data.remainingVnd - amountVnd,
      version: nextVersion
    });
  }

  toSnapshot(): GiftCardSnapshot {
    return Object.freeze({ ...this.data });
  }
}
~~~

**Đóng gói được giữ thế nào?**

- Constructor là **private** ở cấp TypeScript, nên caller được typecheck không thể tạo trực tiếp một GiftCard bằng constructor.
- **fromSnapshot** tập trung kiểm tra trạng thái khi khôi phục đối tượng từ dữ liệu đã có đúng hình dạng.
- Dữ liệu được **sao chép và đóng băng**; ví dụ chỉ có trường nguyên thủy, không giữ mảng hoặc object lồng dễ bị sửa ngầm.
- Chỉ có **redeem** là thao tác làm giảm số dư; không có **setRemainingVnd** hay public mutable record.
- **toSnapshot** xuất **bản sao** cho persistence hoặc trình bày, không đưa ra tham chiếu tới object nội bộ.
- **redeem** không biết database, HTTP client, transaction, identity của người gọi hoặc cơ chế gửi email.

**Giới hạn:** từ khóa **private** và kiểu **Readonly** là bảo vệ ở thời điểm kiểm tra kiểu TypeScript; runtime JavaScript hoặc ép kiểu không an toàn vẫn cần ranh giới xác thực. **Object.freeze** bảo vệ trực tiếp object trong ví dụ này vì các trường đều là dữ liệu nguyên thủy, nhưng không phải phép đóng băng sâu cho mọi kiểu dữ liệu. Nếu khôi phục từ **unknown**, cần parser kiểm tra cấu trúc trước khi gọi fromSnapshot.

### 5.2. API theo ý định thay cho thao tác trên trường

~~~typescript
const card = GiftCard.fromSnapshot({
  cardId: "GC-101",
  status: "ACTIVE",
  remainingVnd: 50_000,
  version: 3
});

const updated = card.redeem(12_000);

console.log(card.remainingVnd);    // 50000
console.log(card.version);         // 3
console.log(updated.remainingVnd); // 38000
console.log(updated.version);      // 4
~~~

Người gọi không còn phải tự nhớ “kiểm tra ACTIVE, kiểm tra tiền dương, kiểm tra đủ số dư, trừ tiền, tăng version”. Những điều kiện **nội tại của GiftCard** nằm tại một điểm duy nhất.

Không nên thay method bằng API kiểu **card.update({remainingVnd: 38000, version: 4})** rồi để caller tự tính. API đó có thể đưa logic sai chỗ trở lại bên ngoài, chỉ dưới một tên khác.

## 6. Sơ đồ phụ thuộc: chuyển hành vi chứ không chuyển hạ tầng

Sau khi tách phần nội tại, cấu trúc mong muốn:

~~~mermaid
flowchart TD
  API["API / Worker / UI adapter"] --> APP["RedeemGiftCard use case"]
  APP --> DOM["GiftCard domain"]
  APP --> REPO["GiftCardRepository port"]
  REPO -. "được triển khai bởi" .-> INFRA["Repository adapter / Database"]
  APP --> OUT["Outbox hoặc cơ chế thông báo"]
~~~

Các mũi tên thể hiện **quan hệ sử dụng về khái niệm**, không bắt buộc tương ứng với mọi câu import trong một framework. Repository implementation được tổ chức theo hướng phụ thuộc phù hợp để tầng miền **không phải import** cơ sở dữ liệu hoặc SDK.

### 6.1. Phân công trách nhiệm

| Thành phần | Trách nhiệm | Không nên gánh thêm |
| --- | --- | --- |
| **GiftCard** | Số dư, trạng thái, điều kiện redeem, phiên bản ở mức đối tượng. | Kết nối DB, gửi email, phân quyền HTTP, đọc session người dùng. |
| **Use case** | Xác thực quyền theo ngữ cảnh, tải đối tượng, gọi redeem, điều phối ghi, kết quả. | Tự lặp công thức trừ số dư và các guard nội tại. |
| **Repository port/adapter** | Truy vấn/ghi dữ liệu, mapping và điều kiện nhất quán được cam kết. | Tự quyết định một thẻ ACTIVE có được trừ bao nhiêu theo quy tắc miền. |
| **Outbox/Notifier** | Phát kết quả hoặc thông báo sau điều kiện giao dịch phù hợp. | Thay đổi số dư GiftCard bằng side effect ngầm. |
| **API mapper/presenter** | Dịch request và response theo hợp đồng bên ngoài. | Tự gán số dư và bypass quy tắc đổi tiền. |

**Dấu hiệu thiết kế sai:** sau khi Move Method, file GiftCard phải import **DatabaseClient**, **EmailSender**, **RequestContext**, hoặc một service lớp cao để thực thi phép trừ số dư. Khi đó phương thức chuyển vào đang vượt ranh giới trách nhiệm.

### 6.2. Đừng tạo phụ thuộc vòng để tránh sửa call site

Một sửa sai dễ gặp:

~~~text
CheckoutService → GiftCard → CheckoutService
~~~

Nếu GiftCard gọi ngược CheckoutService để lấy giá trị đầu vào hoặc phát thông báo, sự tách lớp trở nên vòng tròn. Có thể gặp lỗi khởi tạo, khó test độc lập hoặc thay đổi một module buộc chạm module kia.

**Cách xử lý:** biến dữ liệu cần thiết thành tham số của method nếu đó là dữ kiện ổn định, hoặc giữ quyết định dựa vào hạ tầng ở use case/policy bên ngoài. Không dùng dependency injection để che một vòng phụ thuộc về mặt khái niệm.

## 7. Use case mới: giữ điều phối ngoài GiftCard

Một repository dùng để minh họa hợp đồng lưu trạng thái:

~~~typescript
interface GiftCardRepository {
  findById(
    cardId: string
  ): Promise<GiftCardSnapshot | null>;

  replaceIfVersion(
    cardId: string,
    expectedVersion: number,
    next: GiftCardSnapshot
  ): Promise<boolean>;
}
~~~

**replaceIfVersion** được giả định là một thao tác **so sánh và ghi nguyên tử** ở kho dữ liệu: chỉ một writer có thể thay bản ghi ở phiên bản đang mong đợi. Interface tự nó **không đảm bảo** atomicity; adapter thực tế phải thực thi điều này bằng transaction, conditional update hoặc cơ chế tương đương.

### 7.1. Ứng dụng gọi hành vi miền, không tự trừ số dư

~~~typescript
async function redeemGiftCard(
  repo: GiftCardRepository,
  cardId: string,
  amountVnd: number
): Promise<GiftCardSnapshot> {
  const loaded = await repo.findById(cardId);

  if (loaded === null) {
    throw new Error("GIFT_CARD_NOT_FOUND");
  }

  const card = GiftCard.fromSnapshot(loaded);
  const next = card.redeem(amountVnd);

  const saved = await repo.replaceIfVersion(
    card.cardId,
    card.version,
    next.toSnapshot()
  );

  if (!saved) {
    throw new Error("GIFT_CARD_WRITE_CONFLICT");
  }

  return next.toSnapshot();
}
~~~

Use case biết **quy trình**: tải thẻ, gọi hành vi đúng, thử ghi theo version, xử lý xung đột và trả dữ liệu. Nó không cần đọc **remainingVnd** rồi tự trừ. Đồng thời, GiftCard không cần biết repository là SQL, NoSQL hay API.

**Cần phân biệt hai thay đổi:**

1. **Chuyển trách nhiệm redeem vào GiftCard** có thể là refactoring cấu trúc giữ nguyên quy tắc đầu vào/số dư.
2. **Bổ sung compare-and-set theo version** là một cải thiện về tính nhất quán ghi dữ liệu. Nếu mã cũ ghi đè vô điều kiện, đây có thể **thay đổi hành vi xử lý xung đột**; phải được đánh giá, test và triển khai có chủ đích, không gọi cả hai là refactoring thuần túy.

### 7.2. Phân quyền không tự biến thành method của GiftCard

Nếu quy tắc “khách nào được sử dụng thẻ nào” cần thông tin chủ tài khoản, chính sách bảo mật, campaign hoặc trạng thái giao dịch bên ngoài, use case cần xác minh chúng tại nơi có thẩm quyền.

Không nên đưa cả **UserSession** hoặc **HttpRequest** vào **GiftCard.redeem** chỉ để lớp này “tự quyết định tất cả”. Có thể truyền một **kết quả quyền đã được xác thực** hoặc thiết kế policy có tên rõ, nhưng phải xem threat model và trách nhiệm thực tế trước khi chuyển.

### 7.3. Tác dụng phụ không thể “chuyển theo” một method thuần

Sau khi ghi thành công, hệ thống có thể cần phát sự kiện **GiftCardRedeemed** và gửi biên nhận. Nếu gửi email ngay trong GiftCard.redeem:

- Test bất biến số dư phải mock email.
- Một lỗi mạng có thể xảy ra giữa biến đổi trong bộ nhớ và ghi DB.
- Domain phải biết SDK thông báo.
- Logic giao dịch và retry nằm ở chỗ không thích hợp.

Tốt hơn, use case cùng tầng hạ tầng điều phối **outbox/transaction** hoặc giải pháp thông báo được cam kết. Chỉ gửi sau khi đã xác nhận lưu thành công chưa tự bảo đảm tránh mất sự kiện khi tiến trình chết giữa commit và send; với nghĩa vụ giao tin đáng tin, cần cơ chế bền vững và idempotency riêng.

## 8. “Giữ đóng gói” không đồng nghĩa giấu tất cả dữ liệu

Một đối tượng miền vẫn cần đưa ra thông tin cho phần khác. Vấn đề là **phơi bày cái gì và với hợp đồng nào**.

### 8.1. Đọc trạng thái khác với cho quyền sửa

Các getter **cardId**, **remainingVnd**, **version** trong GiftCard là các quan sát có ý nghĩa. Chúng không cho phép caller ghi số âm hoặc bỏ qua redeem.

Ngược lại, trả về một object nội bộ mutable rồi nói caller “đừng sửa” khiến đóng gói phụ thuộc vào kỷ luật sử dụng.

~~~typescript
// Không nên dùng cách này nếu state có thể bị caller sửa.
class UnsafeCardContainer {
  constructor(
    private readonly state: {
      remainingVnd: number;
    }
  ) {}

  getState() {
    return this.state; // Rò tham chiếu nội bộ.
  }
}
~~~

Caller có thể gọi **getState().remainingVnd = -1**. Ngay cả khi property **state** được đánh dấu private, tham chiếu trả về đã đưa quyền sửa ra ngoài.

### 8.2. Không tạo getter để caller viết lại quyết định miền

Một thiết kế được “đóng gói hình thức”:

~~~typescript
function redeemOutside(card: GiftCard, amountVnd: number): void {
  if (card.remainingVnd >= amountVnd) {
    // Còn thiếu kiểm tra trạng thái và kết quả ghi.
  }
}
~~~

Nếu nhiều caller đều tự kiểm tra **remainingVnd** để quyết định có được trừ hay không, chúng có thể làm tái xuất hiện Feature Envy. **Quan sát để hiển thị** và **quyết định thay thế phương thức redeem** là hai việc khác nhau.

### 8.3. Snapshot là hợp đồng dữ liệu, không phải giấy phép cập nhật

**toSnapshot()** phục vụ lưu trữ, mapping hoặc báo cáo. Nó trả **bản sao** đã kiểm chứng. Caller sửa bản sao (nếu bằng cách nào đó vượt Readonly/freeze) cũng không làm thay đổi GiftCard đang sở hữu dữ liệu.

Tuy nhiên, không nên xuất **toSnapshot** tràn lan nếu chỉ một adapter cần nó. Có thể giới hạn phạm vi module hoặc sử dụng mapper phù hợp để tránh các lớp khác phụ thuộc trực tiếp vào biểu diễn lưu trữ.

## 9. Hạn chế phụ thuộc mới bằng bảng quyết định

Trước khi chuyển một method, hãy liệt kê những thứ nó đang dùng và những thứ nó sẽ cần sau khi chuyển.

| Phụ thuộc của hành vi | Có nên đi vào GiftCard? | Giải thích |
| --- | --- | --- |
| **remainingVnd**, **status**, **version** | Có | Đây là dữ liệu nội tại để bảo vệ bất biến. |
| **amountVnd** | Có, dưới dạng tham số | Là dữ kiện của hành động redeem, không cần field tạm. |
| **Danh tính người dùng từ HTTP session** | Thường không | Xác thực quyền thuộc ranh giới application/security. |
| **GiftCardRepository** | Không đối với phép biến đổi số dư | Persistence là trách nhiệm của use case và adapter. |
| **DatabaseClient** | Không | Domain không nên gắn với một công nghệ lưu trữ. |
| **EmailSender** | Không | Thông báo là side effect của use case hoặc workflow. |
| **Clock/Date.now** | Chỉ khi có quy tắc thời gian nội tại và thiết kế đầu vào phù hợp | Có thể truyền thời điểm đã xác thực thay vì kéo runtime clock vào domain. |
| **Pricing/CampaignPolicy** | Tùy trách nhiệm | Nếu quyết định phụ thuộc chính sách ngoài GiftCard, có thể là policy riêng. |
| **Logger/metrics** | Thường nên ở ranh giới điều phối | Không bắt buộc domain phải biết hạ tầng quan sát. |
| **Money/value object** | Có thể | Hợp lệ nếu giúp bảo vệ đơn vị, số học và bất biến của domain. |

Chủ trương **hạn chế phụ thuộc mới** không có nghĩa phương thức mới tuyệt đối không được nhận tham số. Nó có nghĩa **không buộc lớp sở hữu dữ liệu phụ thuộc vào tầng cao hoặc vào những chi tiết có chu kỳ thay đổi khác**.

### 9.1. Một phép thử về hướng phụ thuộc

Sau refactoring, hỏi:

- GiftCard có thể được import và test trong một môi trường **không có DB/network** không?
- Thay SDK email có làm phải sửa GiftCard không?
- Thêm một use case khác muốn đổi thẻ có thể gọi **redeem** mà không cần khởi tạo CheckoutService không?
- Có chu trình import domain → application → domain không?
- Có thuộc tính private nào phải chuyển thành public để phần cũ tiếp tục hoạt động không?
- Caller có còn tự thực hiện kiểm tra ACTIVE/remaining ở nhiều nơi không?

Nếu câu trả lời cho các câu đầu là **có**, domain đã kéo phụ thuộc không cần thiết; nếu các câu sau lộ ra, đóng gói có thể chưa cải thiện dù code đã chuyển.

## 10. Trường hợp không nên chuyển hành vi vào đối tượng đang được đọc

### 10.1. Trình bày dữ liệu là trách nhiệm của presenter

~~~typescript
type CardSummary = Readonly<{
  cardId: string;
  remainingVnd: number;
}>;

function formatCardSummary(
  card: CardSummary,
  locale: string
): string {
  return new Intl.NumberFormat(locale).format(
    card.remainingVnd
  ) + " VND";
}
~~~

Hàm đọc toàn bộ dữ liệu của CardSummary nhưng mục đích là **định dạng theo locale**. Nó không nên tự động trở thành method của GiftCard nếu như vậy buộc domain phụ thuộc quy tắc giao diện và i18n. **Đọc nhiều trường** không đồng nghĩa đặt sai hành vi.

### 10.2. Ánh xạ hợp đồng ngoài thuộc adapter

Nếu đối tác thanh toán gửi mã **remaining_amount** và **card_state**, một adapter có thể đọc nhiều trường để chuyển thành **GiftCardSnapshot**. Đưa phép ánh xạ JSON phiên bản đối tác vào domain làm rò giao thức ngoài.

### 10.3. Quyết định dựa vào nhiều nguồn dữ liệu

Một quy tắc “GiftCard chỉ được dùng trong chiến dịch khuyến mãi tại chi nhánh đang mở” có thể phải hỏi CampaignPolicy, StoreSchedule và thời gian hiện tại. Không nên nhét toàn bộ repository/các service này vào GiftCard chỉ vì đầu ra cuối là có cho redeem hay không.

Một **domain policy** hoặc **application service** có thể sở hữu phần quyết định ngữ cảnh, rồi gọi **GiftCard.redeem** để thực hiện biến đổi nội tại khi điều kiện đã đạt.

### 10.4. Hành vi thuộc mối quan hệ, không thuộc một đối tượng đơn lẻ

Một phép chuyển tiền giữa hai ví có thể liên quan bất biến **tổng tiền**, hai số dư và tính nguyên tử. Không nên tùy tiện chuyển toàn bộ nghiệp vụ vào **ví nguồn** chỉ vì hàm đang đọc nhiều dữ liệu của ví ấy. Cần xem **aggregate boundary**, transaction và trách nhiệm của ứng dụng. Các thao tác nội tại trên từng ví có thể thuộc ví, còn điều phối chuyển giữa hai ví thuộc một use case có tính nhất quán phù hợp.

## 11. Phương án thay thế: hàm thuần trong module miền

Không phải mọi hành vi nội tại đều phải là method của class. Với kiến trúc **functional core**, một hàm thuần có thể nhận snapshot và trả trạng thái mới, cùng nằm trong **module miền GiftCard**.

~~~typescript
function redeemGiftCardSnapshot(
  current: GiftCardSnapshot,
  amountVnd: number
): GiftCardSnapshot {
  // Phần validation tập trung giống hợp đồng GiftCard.redeem.
  const card = GiftCard.fromSnapshot(current);
  return card.redeem(amountVnd).toSnapshot();
}
~~~

Đoạn trên là một **facade chức năng** dùng lại quy tắc của class, không triển khai hai công thức độc lập. Một thiết kế thuần hàm hoàn chỉnh có thể không cần class mà dùng một factory và các hàm miền tập trung trong module; ví dụ sử dụng class vì dễ minh họa quyền sở hữu dữ liệu và API theo ý định.

Điều cần đánh giá là:

1. **Có một nơi triển khai bất biến không?**
2. **Mọi đường tạo/sửa trạng thái hợp lệ có đi qua nơi đó không?**
3. **Module miền có độc lập khỏi tầng điều phối và hạ tầng không?**
4. **Code có dễ kiểm thử, đọc và thay đổi không?**

Nếu đáp án tốt, functional design không phải Misplaced Behavior chỉ vì các hàm không nằm bên trong một class. **Nơi sở hữu khái niệm quan trọng hơn hình thức dấu chấm.**

## 12. Kiểm thử trước–sau để bảo vệ hành vi

Khi chuyển logic khỏi CheckoutService, test phải xác nhận **bất biến GiftCard**, **quy tắc lỗi**, **snapshot trước–sau** và **hợp đồng điều phối**. Không nên chỉ test rằng method mới đã được gọi.

### 12.1. Bảng expected độc lập

| ID | Trạng thái đầu | amountVnd | Kết quả mong đợi |
| --- | --- | ---: | --- |
| A | ACTIVE, 50.000 VND, version 3 | 12.000 | 38.000 VND, version 4 |
| B | ACTIVE, 50.000 VND, version 3 | 50.000 | 0 VND, version 4 |
| C | ACTIVE, 50.000 VND | 0 | INVALID_REDEMPTION_AMOUNT |
| D | ACTIVE, 50.000 VND | 12,5 | INVALID_REDEMPTION_AMOUNT |
| E | BLOCKED, 50.000 VND | 12.000 | GIFT_CARD_INACTIVE |
| F | ACTIVE, 5.000 VND | 6.000 | INSUFFICIENT_GIFT_CARD_BALANCE |
| G | ACTIVE, 50.000 VND, version MAX_SAFE_INTEGER | 1 | GIFT_CARD_VERSION_OVERFLOW |

Đây là kết quả tính từ **đặc tả minh họa**, không phải gọi implementation mới để làm expected. Các trường hợp A/B phân biệt phép trừ thông thường và trừ đúng số dư; C/D/E/F/G bảo vệ điều kiện và ranh giới.

### 12.2. Test phương thức miền và snapshot cũ

~~~typescript
describe("GiftCard.redeem", () => {
  const initial: GiftCardSnapshot = {
    cardId: "GC-101",
    status: "ACTIVE",
    remainingVnd: 50_000,
    version: 3
  };

  it("returns a valid new snapshot without changing the old", () => {
    const card = GiftCard.fromSnapshot(initial);
    const updated = card.redeem(12_000);

    expect(card.remainingVnd).toBe(50_000);
    expect(card.version).toBe(3);
    expect(updated.remainingVnd).toBe(38_000);
    expect(updated.version).toBe(4);

    expect(initial.remainingVnd).toBe(50_000);
    expect(updated.toSnapshot()).toEqual({
      cardId: "GC-101",
      status: "ACTIVE",
      remainingVnd: 38_000,
      version: 4
    });
  });

  it("can redeem exactly the remaining balance", () => {
    const card = GiftCard.fromSnapshot(initial);
    expect(card.redeem(50_000).remainingVnd).toBe(0);
  });
});
~~~

Kiểm thử theo cú pháp Jest/Vitest. Các test kiểm tra **kết quả và bất biến**, không buộc phải biết phương thức đang nằm trong file nào hoặc gọi helper nội bộ bao nhiêu lần.

### 12.3. Test các lỗi và thứ tự kiểm tra

~~~typescript
describe("GiftCard rejection rules", () => {
  const active = GiftCard.fromSnapshot({
    cardId: "GC-1",
    status: "ACTIVE",
    remainingVnd: 5_000,
    version: 1
  });

  it("rejects invalid amounts", () => {
    expect(() => active.redeem(0))
      .toThrow("INVALID_REDEMPTION_AMOUNT");

    expect(() => active.redeem(-1))
      .toThrow("INVALID_REDEMPTION_AMOUNT");

    expect(() => active.redeem(1.5))
      .toThrow("INVALID_REDEMPTION_AMOUNT");

    expect(() => active.redeem(Number.NaN))
      .toThrow("INVALID_REDEMPTION_AMOUNT");
  });

  it("rejects an inactive card", () => {
    const blocked = GiftCard.fromSnapshot({
      cardId: "GC-2",
      status: "BLOCKED",
      remainingVnd: 5_000,
      version: 1
    });

    expect(() => blocked.redeem(1_000))
      .toThrow("GIFT_CARD_INACTIVE");
  });

  it("rejects overspending", () => {
    expect(() => active.redeem(6_000))
      .toThrow("INSUFFICIENT_GIFT_CARD_BALANCE");
  });

  it("rejects a version overflow", () => {
    const lastVersion = GiftCard.fromSnapshot({
      cardId: "GC-3",
      status: "ACTIVE",
      remainingVnd: 5_000,
      version: Number.MAX_SAFE_INTEGER
    });

    expect(() => lastVersion.redeem(1))
      .toThrow("GIFT_CARD_VERSION_OVERFLOW");
  });
});
~~~

Nếu loại lỗi **RangeError**, chuỗi mã lỗi hoặc thứ tự kiểm tra là hợp đồng được các caller phụ thuộc, cần có thêm assert tương ứng. Test trên tập trung minh họa mã lỗi để người học thấy rõ ý nghĩa.

### 12.4. Differential test với phiên bản cũ

~~~typescript
it("preserves the legacy domain calculation for valid input", () => {
  const initial: GiftCardSnapshot = {
    cardId: "GC-4",
    status: "ACTIVE",
    remainingVnd: 50_000,
    version: 3
  };

  const old = new CheckoutServiceBefore()
    .redeemCardState(initial, 12_000);

  const current = GiftCard.fromSnapshot(initial)
    .redeem(12_000)
    .toSnapshot();

  expect(old).toEqual(current);
  expect(current.remainingVnd).toBe(38_000);
});
~~~

**So trước–sau** bảo vệ tính tương đương trên trường hợp đã thử, nhưng không tự chứng minh mã cũ đúng đặc tả. Vì vậy nên có các **expected độc lập** như bảng ở phần 12.1. Nếu mã cũ chứa lỗi, cần tách quyết định sửa lỗi khỏi thay đổi vị trí method.

## 13. Kiểm thử đúng ranh giới phụ thuộc mới

Khi phương thức mới thuần, có thể test GiftCard **không mock database**. Test use case kiểm tra điều phối qua fake repository, không bắt domain biết fake.

### 13.1. Fake repository kiểm tra version trong ví dụ

~~~typescript
class FakeGiftCardRepository implements GiftCardRepository {
  private current: GiftCardSnapshot;

  constructor(initial: GiftCardSnapshot) {
    this.current = { ...initial };
  }

  async findById(
    cardId: string
  ): Promise<GiftCardSnapshot | null> {
    return cardId === this.current.cardId
      ? { ...this.current }
      : null;
  }

  async replaceIfVersion(
    cardId: string,
    expectedVersion: number,
    next: GiftCardSnapshot
  ): Promise<boolean> {
    if (
      cardId !== this.current.cardId ||
      this.current.version !== expectedVersion
    ) {
      return false;
    }

    this.current = { ...next };
    return true;
  }
}
~~~

Fake này đủ để minh họa hợp đồng **so khớp version** trong một tiến trình và các thao tác tuần tự. Nó **không chứng minh** adapter database thật đã thực thi cập nhật nguyên tử khi có nhiều tiến trình hoặc concurrent transactions.

### 13.2. Test điều phối và kết quả đã lưu

~~~typescript
it("orchestrates redeem through the repository port", async () => {
  const repo = new FakeGiftCardRepository({
    cardId: "GC-5",
    status: "ACTIVE",
    remainingVnd: 20_000,
    version: 2
  });

  const result = await redeemGiftCard(
    repo,
    "GC-5",
    7_000
  );

  expect(result.remainingVnd).toBe(13_000);
  expect(result.version).toBe(3);

  const saved = await repo.findById("GC-5");
  expect(saved?.remainingVnd).toBe(13_000);
});
~~~

Thử thêm trường hợp **không tìm thấy thẻ** và **version conflict** khi adapter báo không ghi được. Nhưng cần tránh “mock để test thứ tự mọi method private”, vì như thế test dễ vỡ theo thay đổi cấu trúc mà không bảo vệ thêm hợp đồng nghiệp vụ.

### 13.3. Test đồng thời thuộc tầng tích hợp

Khi hai request cùng đổi tiền từ một version, một repository **compare-and-set nguyên tử** phải bảo vệ việc không ghi đè mất cập nhật. Tại database, cần test tình huống hai writer tranh chấp cùng bản ghi với cùng **expectedVersion** và xác nhận chỉ một thao tác ghi thành công theo contract.

Không thể dùng FakeGiftCardRepository trong bộ nhớ để kết luận một câu SQL hoặc transaction thực tế an toàn. Với nhiều thao tác ngoài database như thanh toán, tồn kho hoặc outbox, cần kiểm tra toàn vẹn giao dịch và idempotency theo hệ thống.

## 14. Các bẫy phổ biến khi Move Method

### 14.1. Kéo repository vào object miền

~~~typescript
// Không nên chỉ để hợp thức hóa việc "đưa hết hành vi vào GiftCard".
class GiftCardWithDatabase {
  async redeemAndPersist(
    amountVnd: number,
    db: { saveBalance: (value: number) => Promise<void> }
  ): Promise<void> {
    // Domain giờ buộc biết cách ghi dữ liệu.
  }
}
~~~

Một dependency được tiêm qua interface không tự làm ranh giới trở nên đúng. Nếu domain biết nghiệp vụ lưu trữ, versioning và gửi email chỉ để tính số dư, nó vẫn gánh trách nhiệm khác. Interface giúp giảm phụ thuộc kỹ thuật, nhưng không sửa được **sai chỗ về mặt khái niệm**.

### 14.2. Đổi private field thành public để khỏi sửa caller

Một method chuyển sang class khác nhưng cần trực tiếp ghi **card.remainingVnd**. Nhóm bật trường sang public, làm mọi caller có thể trừ tiền không qua validation.

**Hướng tránh:** chuyển phần **thực thi bất biến** vào nơi sở hữu state, giữ field private; caller chỉ gọi thao tác có tên. Nếu cần đọc, cung cấp quan sát tối thiểu hoặc snapshot an toàn.

### 14.3. Tạo hàng chục getter và lặp lại phép tính ở bên ngoài

Nếu sau Move Method, use case vẫn kiểm tra **card.status === "ACTIVE" && card.remainingVnd >= amount** để quyết định rồi mới gọi redeem, quy tắc có thể bị lặp lại. Việc hiển thị số dư là hợp lệ, nhưng caller không nên tự dựng lại quyết định miền khi đã có **redeem** làm nơi bảo vệ.

### 14.4. Chuyển phương thức vì có nhiều getter, bỏ qua vai trò mapper

Một JSON serializer có thể đọc toàn bộ GiftCard để tạo API response. Chuyển hàm này vào GiftCard làm domain biết tên trường theo phiên bản API và dễ bị thay đổi cùng giao thức ngoài.

**Hướng tránh:** giữ mapping ở adapter/presenter; chỉ đưa hành vi nội tại về domain.

### 14.5. Đưa logic có nhiều nguồn dữ liệu vào một entity

Nếu điều kiện giảm giá cần CampaignRepository, CustomerProfile và lịch hiện tại, không nên bắt entity đơn lẻ chứa toàn bộ dependency. Cần một policy/service có tên rõ, rồi truyền kết quả hoặc dữ liệu thích hợp cho hành vi nội tại nếu cần.

### 14.6. Tạo phụ thuộc vòng hoặc đảo hướng import

Một class miền import lớp application để gọi lại một chức năng; rồi application import domain. Dù mã biên dịch được, thay đổi hai tầng bắt đầu ràng buộc lẫn nhau.

**Hướng tránh:** giữ sơ đồ phụ thuộc một chiều, phân tách port/adapter và kiểm tra import thực tế sau khi chuyển.

### 14.7. Mất tính tương thích API khi xóa phương thức cũ

Một **CheckoutService.redeemCardState** có thể đang được gọi từ nhiều caller hoặc thư viện ngoài. Nếu xóa ngay sau khi thêm GiftCard.redeem, đó là thay đổi chữ ký.

**Hướng tránh:** xác minh caller; có thể giữ một **wrapper chuyển tiếp** có thời hạn trong quá trình migration, bảo vệ lỗi/kết quả cũ. Không giữ wrapper vĩnh viễn nếu nó không còn giá trị, nhưng cũng không xóa hợp đồng đã cam kết một cách âm thầm.

### 14.8. Hợp nhất việc sửa bug với việc chuyển hành vi

Nếu mã cũ cho phép số dư âm hoặc bỏ kiểm tra BLOCKED, thêm guard là sửa bug/chính sách chứ không chỉ Move Method. Cần expected và phê duyệt riêng nếu hành vi đổi có tác động tới consumer.

### 14.9. Biến đối tượng miền thành “God Object”

Do muốn mọi hành vi về đúng nơi, nhóm đưa tính phí, mã giảm giá, xác thực quyền, persistence, audit và format tiền vào GiftCard. Lớp trở thành **Large Class** với nhiều lý do thay đổi.

**Hướng tránh:** đặt trách nhiệm dựa trên invariant và ownership, không đếm số method đọc dữ liệu của GiftCard.

### 14.10. Cho rằng constructor private đủ bảo vệ dữ liệu ngoài

TypeScript private constructor không thay parser cho JSON, cũng không khiến repository trả đúng kiểu ở runtime. Phải kiểm tra giá trị và giới hạn số ở ranh giới, tránh dùng **as GiftCardSnapshot** trên dữ liệu chưa đáng tin.

## 15. Move Method hay Extract Function, Extract Class, Introduce Parameter Object?

| Tình huống được xác nhận | Lựa chọn có thể phù hợp | Lưu ý về đóng gói/phụ thuộc |
| --- | --- | --- |
| Một phép biến đổi chỉ phụ thuộc state nội tại và tham số hành động. | **Move Method** vào entity/value object. | Không mở setter công khai; giữ invariant. |
| Logic có thể làm thành hàm thuần trong module miền. | **Extract Function** vào module đúng trách nhiệm. | Đảm bảo caller không bypass validation. |
| Nhiều trường đi cùng nhau và có bất biến chung. | **Extract Class / Value Object**. | Chỉ tạo lớp có khái niệm thật; không phải túi dữ liệu mới. |
| Nhiều tham số cùng mô tả một hành động. | **Introduce Parameter Object**. | Không giấu I/O và dịch vụ ngoài trong context. |
| Quy tắc kết hợp nhiều đối tượng, cần dữ liệu ngoài. | **Domain Policy / Application Service**. | Không gán cả nghiệp vụ vào một entity chỉ vì nó được đọc nhiều. |
| Chỉ cần format, serialize hoặc map dữ liệu. | **Giữ tại Presenter/Adapter**. | Tránh domain phụ thuộc API hoặc UI. |
| Phương thức thuần chuyển tiếp, không có ranh giới riêng. | **Inline Method / Remove Middle Man**. | Không xóa wrapper là public contract hoặc port hợp lệ. |
| Một quy tắc mới phải thay nhiều caller tự so field. | Tập trung predicate/hành vi tại chủ sở hữu. | Không gộp hai chính sách chỉ giống cú pháp. |

Đừng làm mọi phép chuyển cùng lúc. Một thay đổi nhỏ, có test rõ và phụ thuộc ổn định thường an toàn hơn một đợt đổi tên/lớp lớn khiến khó xác định nguyên nhân hồi quy.

## 16. Chi phí kiến trúc khi chuyển sai chỗ

Không phải phụ thuộc mới nào cũng cùng rủi ro. Một domain method nhận **Money** hoặc **DiscountRate** có thể là thiết kế tốt nếu đó là khái niệm miền. Nhưng import **HTTP client** hoặc **DatabaseSession** thường đưa yếu tố có vòng đời khác vào miền.

### 16.1. Phân loại coupling

| Kiểu kết dính | Ví dụ | Đánh giá |
| --- | --- | --- |
| **Kết dính miền có chủ đích** | GiftCard sử dụng Money để biểu diễn số dư. | Có thể tốt nếu hai khái niệm có cùng trách nhiệm miền. |
| **Kết dính dữ liệu được kiểm soát** | Redeem nhận amountVnd qua tham số. | Hợp lý vì đó là dữ kiện hành động. |
| **Kết dính chính sách đa nguồn** | GiftCard phải tải chương trình khách hàng thân thiết từ DB. | Cần xem lại chủ sở hữu và tầng điều phối. |
| **Kết dính hạ tầng** | GiftCard import SQLClient hoặc EmailSDK. | Thường là tín hiệu chuyển quá tay. |
| **Kết dính giao diện** | GiftCard tạo localized HTML receipt. | Thường nên thuộc presenter/template. |
| **Phụ thuộc vòng** | GiftCard ↔ CheckoutService. | Rủi ro cao về kiến trúc và khả năng thay đổi. |

### 16.2. Quan sát dependency graph sau refactor

Khi review, kiểm tra cả **import thực tế**, **constructor parameters**, **dependencies được tiêm**, **type references** và **đường gọi trong runtime**. Một project có thể tránh import trực tiếp nhưng vẫn chuyển vòng phụ thuộc qua một service locator hoặc generic context.

Một phương thức được coi là đơn giản hơn nếu **trách nhiệm rõ hơn và phụ thuộc cần hiểu ít hơn**, không nhất thiết nếu file nó nằm trong ngắn hơn.

### 16.3. Chỉ số nào có ích?

- **Số module phải sửa khi đổi quy tắc redeem**: giảm xuống nếu invariant có một nơi sở hữu.
- **Số nơi có thể ghi remainingVnd**: nên được thu hẹp vào API hợp lệ.
- **Số dependency hạ tầng trong module GiftCard**: nên bằng không nếu domain được thiết kế độc lập.
- **Số vòng import**: tăng sau refactor là dấu hiệu đáng điều tra.
- **Tính dễ kiểm thử**: unit test GiftCard không cần DB/network.
- **Số nơi kiểm tra ACTIVE/remaining**: giảm nếu các quyết định nội tại được tập trung.
- **Chi phí mapping/serialization**: không tăng quá mức chỉ vì tạo wrapper mới.

Không có ngưỡng máy móc như “một method đọc ba getter thì bắt buộc Move Method”. Dùng chỉ số để **đặt câu hỏi và so kết quả**, kết hợp lịch sử thay đổi và lỗi thực tế.

## 17. Quy trình chuyển hành vi an toàn từ đầu tới cuối

### Bước 1 — Xác định hành vi và lý do nghi vấn

Chỉ rõ phương thức nào đang đặt sai và tại sao: **CheckoutService tự bảo vệ số dư GiftCard**. Ghi kết quả cần cải thiện như ngăn caller đổi số dư sai, giảm Duplicate Code và gom ranh giới bất biến.

### Bước 2 — Lập sơ đồ đọc/ghi dữ liệu và dependency

Ghi những trường được đọc, những trường được thay, dependency đang dùng và side effect. Đánh dấu phần thuộc **đối tượng miền**, **chính sách liên miền**, **use case** và **infrastructure**.

### Bước 3 — Xác nhận hợp đồng trước khi đổi mã

Liệt kê giá trị biên, trạng thái, mã lỗi, thứ tự ưu tiên lỗi, phản ứng khi repository thất bại, và tác dụng phụ. Với tiền, xác nhận đơn vị và kiểu số; với concurrency, xác nhận trách nhiệm của version/transaction.

### Bước 4 — Viết test bảo vệ hành vi hiện tại

Có characterization test nếu code kế thừa thiếu tài liệu; có test theo đặc tả độc lập cho quy tắc đã xác nhận. Đừng khóa nhầm bug cũ thành yêu cầu vĩnh viễn.

### Bước 5 — Extract phần nội tại trước khi Move

Tách phép biến đổi số dư khỏi repository, email, HTTP và tính toán chiến dịch. Nếu chưa thể tách mà không cần nhiều dependency mới, có thể hành vi **không thuộc một entity duy nhất**.

### Bước 6 — Chọn đúng chủ sở hữu

Đưa invariant về GiftCard hoặc module miền GiftCard. Đảm bảo API theo ý định **redeem(amount)**, không mở **setRemaining()** và không đưa reference mutable ra ngoài.

### Bước 7 — Chỉ thêm dependency thật sự cần thiết

Kiểm tra constructor, tham số, module import và dependency graph. Giữ clock/policy/I/O ở nơi phù hợp; nếu cần dữ liệu từ ngoài, truyền giá trị đã xác thực hoặc tạo policy riêng.

### Bước 8 — Giữ use case điều phối

Cho use case tải dữ liệu, kiểm tra quyền, gọi GiftCard.redeem, ghi có điều kiện và thông báo theo cơ chế đúng. Việc bổ sung optimistic locking hoặc outbox cần được đánh giá như một thay đổi riêng về nhất quán nếu mã cũ chưa có.

### Bước 9 — Di chuyển caller từng bước và giữ tương thích nếu cần

Đọc vị trí sử dụng method cũ. Có thể giữ wrapper tạm, rồi loại bỏ sau khi consumer đã chuyển đổi. Không sửa dữ liệu schema hoặc API công khai mà thiếu lộ trình.

### Bước 10 — Kiểm chứng và đánh giá lại trách nhiệm

Chạy test nghiệp vụ, lỗi, integration/concurrency phù hợp; xác nhận domain không có dependency hạ tầng, trạng thái không bị phơi ra và một thay đổi redeem không còn phải sửa nhiều nơi. Chỉ kết luận thành công khi **đóng gói và khả năng bảo trì thực sự tốt hơn**.

## 18. Bài tập tự đánh giá

### Bài A — Service tự trừ số dư thẻ

CheckoutService đọc **status**, **remainingVnd**, tự trừ, rồi cập nhật version. Job xử lý đối tác cũng có cùng đoạn kiểm tra.

**Hướng phân tích:** Có bằng chứng hành vi nội tại GiftCard bị phân tán. Có thể trích xuất **redeem** vào GiftCard hoặc module miền, còn lưu trữ và điều phối ở application service. Test điều kiện, số dư, version và lỗi trước–sau.

### Bài B — Muốn di chuyển cả repository vào GiftCard

Sau Move Method, một người đề xuất **card.redeemAndSave(amount, databaseClient)** để caller chỉ còn một dòng.

**Hướng phân tích:** Đây là ứng viên chuyển quá nhiều trách nhiệm. GiftCard nên bảo vệ biến đổi nội tại; application/repository bảo vệ persistence. Một API ít dòng hơn không tự tạo thiết kế đúng.

### Bài C — Presenter đọc nhiều trường của entity

Một presenter đọc cardId, remainingVnd và trạng thái để render thẻ quà tặng theo locale. Reviewer coi đó là Feature Envy và muốn thêm **card.renderHtml(locale)**.

**Hướng phân tích:** Cần đánh giá lý do thay đổi. Định dạng UI thường thuộc presenter, không phải domain. Việc đọc nhiều trường để trình bày không đủ chứng minh hành vi đặt sai chỗ.

### Bài D — Getter trả về mảng mutable

Một Order có private lines nhưng getLines() trả chính mảng nội bộ. Các caller có thể gọi push và sửa giá.

**Hướng phân tích:** Đóng gói đã bị phá qua alias, dù field được khai báo private. Cần snapshot chỉ đọc có sao chép thích hợp hoặc API hành vi như addLine với validation. Không dùng readonly ở một reference để tự kết luận mọi alias đã an toàn.

### Bài E — Chuyển phương thức tạo vòng phụ thuộc

Class A gọi method của B; sau Move Method, B phải import lại A để lấy một config. Hai module trở thành **A ↔ B**.

**Hướng phân tích:** Cần tách dữ kiện thành tham số, xem lại chủ sở hữu policy hoặc giữ hành vi ở một module thứ ba đúng trách nhiệm. Đừng dùng service locator để giấu vòng phụ thuộc.

### Bài F — Một quy tắc liên quan hai aggregate

Chuyển số dư giữa hai ví cần trừ ví nguồn, cộng ví đích và ghi cùng transaction. Người sửa muốn chuyển toàn bộ vào ví nguồn.

**Hướng phân tích:** Các phép đổi số dư nội tại có thể thuộc từng ví, nhưng phối hợp giữa hai aggregate và giao dịch thuộc use case/transaction boundary. Tránh nhét repository ví đích vào ví nguồn chỉ để “mọi thứ ở một class”.

### Bài G — Test xanh nhưng API đã thay đổi

Phương thức public cũ **CheckoutService.redeemCardState** bị xóa, test nội bộ dùng GiftCard.redeem vẫn xanh nhưng một thư viện đối tác còn gọi chữ ký cũ.

**Hướng phân tích:** Đây là thay đổi tương thích. Cần tra consumer, có wrapper/deprecation hoặc kế hoạch version rõ. Test unit không chứng minh public contract được giữ.

### Bài H — Đồng thời cùng version

Hai request cùng load GiftCard version 4, mỗi request redeem một khoản hợp lệ theo số dư ban đầu và đều muốn ghi version 5.

**Hướng phân tích:** GiftCard.redeem bảo vệ invariant của mỗi snapshot, **không tự ngăn lost update**. Repository cần cập nhật có điều kiện nguyên tử hoặc transaction phù hợp; test tích hợp phải kiểm tra xung đột.

### Bài I — Hành vi theo chiến dịch được đẩy vào GiftCard

GiftCard cần xác định khách có thuộc chiến dịch VIP theo ngày và cửa hàng đang mở hay không. Nhóm đề xuất inject CustomerRepository, CampaignApi và Clock vào entity.

**Hướng phân tích:** Phần quyết định ngữ cảnh có thể thuộc domain policy hoặc use case. GiftCard không nên biến thành điểm điều phối nhiều nguồn bên ngoài; truyền kết quả đã xác minh hoặc tạo policy đúng ranh giới.

### Bài J — Functional design bị đánh đồng với Feature Envy

Một module GiftCard thuần hàm có **createGiftCard**, **redeemGiftCard** và test bất biến, còn dữ liệu là immutable record. Reviewer yêu cầu biến mọi hàm thành method của một class chỉ vì hàm nhận record.

**Hướng phân tích:** Chưa có bằng chứng phải đổi. Nếu các hàm miền có một chủ sở hữu, validation được bảo vệ và dependency rõ, functional core có thể đúng thiết kế. Quyết định theo bất biến và lý do thay đổi, không theo cú pháp.

## 19. Checklist code review khi chuyển hành vi

- **Nguyên nhân:** phương thức đang làm quyết định thuộc khái niệm nào? Có bằng chứng về rủi ro bảo trì hoặc invariant bị rải rác không?
- **Chủ sở hữu:** hành vi thật sự thuộc đối tượng dữ liệu, một domain policy, application service hay adapter?
- **Đóng gói:** sau Move Method, các field quan trọng vẫn private và không có setter bypass bất biến chứ?
- **API theo ý định:** caller yêu cầu hành động như redeem hay tự gán giá trị?
- **Aliasing:** có trả reference mutable hoặc chia sẻ object nội bộ không?
- **Phụ thuộc:** lớp đích có phải import repository, HTTP, UI, SDK, logger hoặc một service cao hơn không?
- **Vòng phụ thuộc:** dependency graph có xuất hiện import cycle hoặc service locator giấu cycle không?
- **Tính thuần và side effect:** phần biến đổi miền có thể test không cần I/O không, và ai điều phối persistence?
- **Đồng thời:** nếu nhiều writer, hợp đồng save/version/transaction có được bảo vệ không?
- **Tương thích:** caller của method cũ, API công khai, sự kiện và dữ liệu lưu trữ có được xem xét không?
- **Test:** có bảng expected, test lỗi, kết quả trước–sau và integration test đúng ranh giới không?
- **Kết quả bảo trì:** thêm một quy tắc GiftCard mới có ít nơi sửa hơn mà không tăng coupling sai tầng không?

Một mô tả pull request rõ ràng có thể viết:

> **Dấu hiệu:** CheckoutService trực tiếp đọc trạng thái/số dư GiftCard để kiểm tra và trừ tiền. Quy tắc có nguy cơ lặp lại ở luồng khác.  
> **Phạm vi chuyển:** chuyển điều kiện amount hợp lệ, ACTIVE, đủ số dư và tăng version vào GiftCard.redeem; đối tượng trả snapshot mới, không lộ setter.  
> **Phạm vi giữ:** use case vẫn chịu trách nhiệm xác thực quyền, repository, transaction và phát sự kiện.  
> **Phụ thuộc:** GiftCard không import cơ sở dữ liệu, email, HTTP hoặc CheckoutService; không tạo vòng import.  
> **Kiểm chứng:** test số dư 50.000 → 38.000, trừ hết số dư, BLOCKED, số tiền sai, không đủ tiền, version overflow; so kết quả cũ/mới; test repository xung đột.  
> **Tương thích:** xác minh caller cũ và wrapper nếu cần; thay đổi CAS/outbox được quản lý như một quyết định về consistency riêng.  
> **Tiêu chí:** bất biến số dư có một chủ sở hữu, các thành phần điều phối không còn tự trừ tiền, dependency graph rõ và test không phức tạp hơn.

## Kết luận

**Misplaced Behavior** cần được sửa khi một thành phần đang quyết định thay cho chủ sở hữu thực sự của dữ liệu hoặc chính sách, làm **bất biến khó bảo vệ, logic bị nhân bản và thay đổi lan rộng**. Nhưng chuyển nguyên một phương thức sang đối tượng nó đọc nhiều dữ liệu nhất có thể tạo lỗi thiết kế mới: **lộ trạng thái, mở setter, phụ thuộc hạ tầng, vòng import hoặc một lớp miền quá nhiều trách nhiệm**.

Cách chuyển an toàn là xác định **phần hành vi nội tại**, tách nó khỏi điều phối và I/O, đặt nó tại đối tượng hoặc module miền có chủ sở hữu đúng, giữ API theo ý định, dùng snapshot an toàn và bảo vệ mọi đường cập nhật bằng test. Những chính sách phụ thuộc nhiều nguồn, dữ liệu tích hợp và side effect vẫn có thể nằm ngoài entity mà không phải code smell.

**Đích đến của Move Method không phải “ít phương thức ở service” hay “nhiều phương thức ở entity”, mà là một thiết kế giữ đóng gói, hạn chế phụ thuộc mới, rõ trách nhiệm và dễ thay đổi mà không phá hợp đồng đã được kiểm chứng.**
