# Cân nhắc chi phí sao chép và yêu cầu hiệu năng trước khi đổi mô hình dữ liệu

Một nhóm phát hiện code smell **Mutable Data (dữ liệu khả biến)** trong mô-đun quản lý tồn kho: một mảng sản phẩm được chia sẻ giữa nhiều service, các caller có thể sửa trực tiếp số lượng và đôi khi làm mất dữ liệu đã đọc trước đó. Nhóm đề xuất chuyển mọi trạng thái sang bất biến bằng cách **sao chép toàn bộ danh sách sau mỗi thao tác**. Cách làm này có thể làm hành vi dễ dự đoán hơn, nhưng nếu danh sách có hàng trăm nghìn dòng và mỗi giây có nhiều cập nhật, chi phí phân bổ bộ nhớ, duyệt mảng và thu gom rác có thể trở nên đáng kể.

Ngược lại, giữ **mọi thứ mutable** chỉ vì muốn nhanh cũng nguy hiểm: alias chia sẻ, cập nhật không kiểm soát, race condition và snapshot bị sửa ngầm có thể gây lỗi dữ liệu khó truy vết. Quyết định tốt không phải chọn một cực đoan, mà là xác định **bất biến nào cần bảo vệ, dữ liệu có kích thước bao nhiêu, tần suất đọc/ghi thế nào, cần giữ bao nhiêu phiên bản và các yêu cầu hiệu năng nào đã được đo**.

Bài học thuộc chương **Dữ liệu khả biến** của module Code Smell, tập trung vào việc **cân nhắc chi phí sao chép trước khi đổi mô hình dữ liệu**. Ta sẽ nhận diện các rủi ro của mutation, so sánh những cách lưu trạng thái bằng TypeScript, phân tích độ phức tạp, xây dựng kiểm thử và kế hoạch đo đạc, rồi chọn refactoring dựa trên ngữ cảnh thay vì quy tắc “immutable luôn tốt” hoặc “copy luôn chậm”.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **mutation có kiểm soát** với **mutable state bị chia sẻ không kiểm soát**, và giải thích vì sao chỉ trường hợp sau mới là ứng viên code smell mạnh.
2. Phân tích chi phí của **sao chép toàn bộ**, **sao chép nông có structural sharing**, **batch update** và **cập nhật tại chỗ**.
3. Nhận diện tác động đến **CPU, bộ nhớ, GC, độ trễ p95/p99, số phiên bản cần giữ và hiệu năng đọc/ghi**.
4. Hiểu giới hạn của **Readonly**, **Object.freeze**, **Map**, các kiểu tham chiếu lồng nhau và cách kiểm soát alias.
5. Thiết kế kiểm thử bảo toàn bất biến nghiệp vụ, hành vi quan sát được, snapshot trước–sau và cạnh tranh cập nhật ở tầng lưu trữ.
6. Đưa ra lựa chọn refactoring theo **bằng chứng đo được và yêu cầu thật**, không theo ngưỡng số dòng hoặc niềm tin chủ quan.

## 1. Mutable Data: vấn đề là quyền sửa, không chỉ sự tồn tại của phép gán

**Mutable data** là dữ liệu có thể thay đổi trạng thái sau khi được tạo. Việc này không tự động sai: bộ đệm mạng, cache có giới hạn, bộ đếm nội bộ hoặc một cấu trúc làm việc tạm trong thuật toán thường cần mutation để đạt hiệu quả phù hợp.

Code smell xuất hiện khi nhiều thành phần **cùng giữ tham chiếu tới một đối tượng có thể sửa** mà không có hợp đồng rõ về:

- **Ai sở hữu quyền ghi** và khi nào được phép ghi.
- **Bất biến** phải giữ sau mỗi thay đổi.
- **Ai đang giữ snapshot** và liệu snapshot ấy có được phép thay đổi không.
- **Thứ tự hành động và side effect** khi dữ liệu thay đổi.
- **Cập nhật đồng thời** giữa request, task hoặc tiến trình.
- **Khả năng hoàn tác, audit và tái hiện lỗi** từ trạng thái cũ.

Ví dụ:

~~~typescript
type MutableStockLine = {
  sku: string;
  available: number;
};

const sharedStock: MutableStockLine[] = [
  { sku: "BOOK-1", available: 10 }
];

function reserveWithoutGuard(sku: string, quantity: number): void {
  const line = sharedStock.find(item => item.sku === sku);
  if (line) line.available -= quantity;
}

// Một caller giữ tham chiếu và nghĩ rằng đây là dữ liệu tại thời điểm đọc:
const previousStock = sharedStock;
reserveWithoutGuard("BOOK-1", 3);

console.log(previousStock[0].available); // 7, không còn là ảnh chụp 10.
~~~

Ở đây **previousStock** không phải bản sao. Nó chỉ là một **alias** trỏ tới cùng mảng. Nếu thao tác tiếp tục trừ 20, số lượng có thể âm vì hàm thiếu validation. Vấn đề là **mutation không có ranh giới**, không phải bản thân toán tử trừ.

### 1.1. Những câu hỏi nên xác minh trước refactoring

| Quan sát | Câu hỏi cần hỏi | Không nên kết luận vội |
| --- | --- | --- |
| Có phép gán hoặc push vào mảng. | Mảng này chỉ thuộc một scope ngắn hay được chia sẻ giữa nhiều caller? | “Có mutation là code smell.” |
| Có bug do snapshot bị đổi sau khi tạo. | Những tham chiếu nào chia sẻ object lồng nhau? | “Chỉ dùng spread là xong.” |
| Có hàng chục setter trên domain entity. | Setter có cho phép phá bất biến không? | “Đổi toàn bộ sang copy sâu sẽ an toàn.” |
| Có hot loop cập nhật một bộ đếm. | Bộ đếm có thoát ra ngoài phạm vi sở hữu không? | “Bắt buộc phải tạo object mới ở mỗi vòng.” |
| Có nhiều request cập nhật cùng bản ghi. | Tranh chấp nằm ở memory hay ở database? | “Immutable sẽ tự hết race condition.” |
| Có collection lớn và lưu lịch sử. | Có bao nhiêu phiên bản sống cùng lúc, cập nhật ở vùng nào? | “Structural sharing luôn O(1).” |

**Nhiệm vụ chẩn đoán:** xác định rủi ro dữ liệu và quyền sở hữu trước, sau đó mới xem cách tổ chức trạng thái nào đáp ứng được hiệu năng.

## 2. Định nghĩa đúng “chi phí sao chép”

Khi nói **“copy object”**, cần phân biệt ít nhất bốn thao tác.

### 2.1. Gán tham chiếu: không phải sao chép dữ liệu

~~~typescript
const original = [{ sku: "A", available: 5 }];
const alias = original;

alias[0].available = 2;
console.log(original[0].available); // 2
~~~

Gán tham chiếu thường có chi phí nhỏ, nhưng không tạo snapshot độc lập. **original** và **alias** chia sẻ cả mảng lẫn phần tử.

### 2.2. Sao chép nông: tạo container, vẫn chia sẻ phần tử

~~~typescript
const original = [{ sku: "A", available: 5 }];
const shallow = original.slice();

shallow.push({ sku: "B", available: 8 });
console.log(original.length); // 1: mảng riêng.

shallow[0].available = 2;
console.log(original[0].available); // 2: phần tử vẫn dùng chung.
~~~

**slice**, spread của mảng và spread object là **shallow copy**. Chúng sao chép cấu trúc bên ngoài, **không tự sao chép các object lồng nhau**. Nếu phần tử mutable, clone nông chưa đảm bảo snapshot cũ bất biến.

### 2.3. Sao chép sâu: tách dữ liệu lồng nhau, chi phí có thể lớn

Với cấu trúc N phần tử, sao chép mọi phần tử và cấu trúc con thường cần thời gian/bộ nhớ tỷ lệ với **lượng dữ liệu được sao chép**, không chỉ số trường ở root.

Một giải pháp như **structuredClone** có điều kiện áp dụng tùy loại dữ liệu và runtime; nó không thay thế việc thiết kế bất biến, xác thực nghiệp vụ hoặc xử lý mọi tài nguyên như socket, class instance và database handle. Không nên đưa mọi object miền qua JSON stringify/parse để “deep clone”: cách đó thay đổi cách biểu diễn một số kiểu dữ liệu và không bảo tồn mọi hành vi.

### 2.4. Structural sharing: chỉ thay phần cần thay

Trong một mô hình bất biến hợp lý, **các phần không thay đổi được chia sẻ lại** giữa phiên bản cũ và mới, với điều kiện chúng không thể bị sửa ngầm.

Ví dụ:

~~~typescript
const first = Object.freeze({ sku: "A", available: 5 });
const second = Object.freeze({ sku: "B", available: 8 });

const before = Object.freeze([first, second]);
const after = Object.freeze([
  Object.freeze({ sku: "A", available: 4 }),
  second
]);

console.log(before[0].available);  // 5
console.log(after[0].available);   // 4
console.log(before[1] === after[1]); // true: chia sẻ phần tử bất biến.
~~~

Ở đây ta vẫn **tạo một mảng mới**. Việc chia sẻ các phần tử không đổi tiết kiệm chi phí clone từng object, **nhưng sao chép mảng N phần tử vẫn tốn O(N)**. Không được gọi cách này là “cập nhật O(1)” chỉ vì có structural sharing.

## 3. Những gì cần biết về hiệu năng trước khi quyết định

Không có một chiến lược tối ưu cho tất cả trường hợp. Cần biết đặc tính **workload**:

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Tổng số phần tử N và kích thước mỗi phần tử? | Quyết định chi phí clone và bộ nhớ nền. |
| Tỷ lệ đọc/ghi, số lần cập nhật mỗi request? | Bản snapshot có lợi cho nhiều reader nhưng copy thường xuyên có thể đắt. |
| Cần giữ bao nhiêu phiên bản cùng lúc? | Lịch sử dài làm tăng bộ nhớ giữ sống, dù đã chia sẻ phần tử. |
| Truy cập theo chỉ số, theo khóa hay theo vùng? | Array, Map và cây persistent có độ phức tạp khác nhau. |
| Có SLA về throughput, p95, p99 hoặc bộ nhớ đỉnh? | Tối ưu phải đáp ứng yêu cầu đo được, không phải tốc độ suy đoán. |
| Có side effect và nhiều writer đồng thời không? | Trạng thái nội bộ bất biến không thay thế transaction hoặc kiểm soát phiên bản. |
| Bộ dữ liệu có lồng sâu hoặc chứa Date, Map, Set, class instance không? | Shallow copy/freeze có thể không bảo vệ trạng thái bên trong. |
| Mã có chạy trong hot path hay chỉ tác vụ quản trị? | Chi phí copy chỉ đáng lo khi đủ tần suất và kích thước. |

### 3.1. Độ phức tạp: so đúng loại thao tác

Với N dòng tồn kho và K cập nhật trên một trạng thái:

| Cách tổ chức | Một cập nhật theo SKU | Bộ nhớ phụ cho cập nhật | Ghi chú |
| --- | --- | --- | --- |
| **Array tìm tuyến tính rồi copy array** | O(N) tìm + O(N) copy | O(N) tham chiếu mảng mới | Phần tử không đổi có thể được chia sẻ nếu bất biến. |
| **Clone sâu toàn bộ N object** | O(N) hoặc cao hơn tùy cấu trúc con | O(kích thước toàn bộ đồ thị được clone) | Thường tốn hơn khi chỉ một dòng thay đổi. |
| **Map mutable private, lookup theo SKU** | O(1) trung bình cho lookup/update | O(1) trung bình cho một thay đổi | Giả định hash map trong điều kiện thông thường; không bảo vệ race ở DB. |
| **Copy toàn bộ Map rồi update** | O(N) để copy Map | O(N) | ReadonlyMap không tự biến Map thành persistent map. |
| **Persistent map/tree có structural sharing** | Thường O(log N) cho cấu trúc cây cân bằng | O(log N) nút mới | Tùy cấu trúc và thư viện; không khẳng định mọi implementation giống nhau. |
| **Batch K thay đổi, copy array một lần** | O(N + K) nếu đã xây chỉ mục theo SKU phù hợp | O(N + K) tạm thời | Khác với K lần copy O(KN); phải xử lý validation và tính nguyên tử. |

Các ký hiệu **O(...)** diễn tả xu hướng khi quy mô tăng, không đo các hằng số như overhead object, locality, cache CPU, GC và tối ưu của JavaScript engine. Một thuật toán có Big-O tốt hơn chưa chắc nhanh hơn với N nhỏ.

### 3.2. Phân biệt lượng dữ liệu copy với lượng dữ liệu giữ sống

Giả sử mỗi lần thay một dòng, ta tạo một mảng N phần tử mới và dùng lại N−1 object bất biến.

- Nếu chỉ **giữ phiên bản mới nhất**, các mảng cũ có thể được GC thu hồi khi không còn tham chiếu.
- Nếu giữ **K phiên bản lịch sử**, có thể phải giữ K mảng chứa N tham chiếu: tổng bộ nhớ cho các mảng có xu hướng **O(KN)**, dù object từng dòng được chia sẻ.
- Nếu dùng một cấu trúc persistent được thiết kế đúng, các bản cập nhật thường chỉ tạo một số nút theo đường thay đổi, giúp nhiều phiên bản cùng sống tiết kiệm hơn.
- Nếu thực hiện **deep copy** ở mỗi bản, còn tạo bản sao của từng phần tử và dữ liệu lồng bên trong.

Đó là lý do hai đoạn mã cùng “immutable” có thể có đặc tính hiệu năng khác nhau rất xa.

## 4. Ca thực hành: tồn kho nhiều SKU

Giả định nghiệp vụ:

- Mỗi SKU xuất hiện đúng một lần trong tập tồn kho.
- **available** là số nguyên an toàn không âm.
- Một thao tác **reserve(sku, quantity)** cần quantity là số nguyên an toàn dương.
- Chỉ được trừ khi available còn đủ.
- Mỗi lần đặt chỗ thành công tăng **version** một đơn vị; thao tác lỗi không làm thay trạng thái.
- Phiên bản trước phải **không đổi** nếu được sử dụng như một snapshot lịch sử.

Các ràng buộc là giả định dùng cho bài. Trong hệ thống bán hàng thực, “available” có thể còn phụ thuộc kho, lô hàng, thời hạn giữ chỗ, audit và thời điểm xác nhận đơn. Chúng cần chính sách rõ và kiểm tra nhất quán ở tầng lưu trữ, không thể chỉ giải quyết bằng một mảng trong bộ nhớ.

### 4.1. Kiểu dữ liệu biểu diễn snapshot

~~~typescript
type StockLine = Readonly<{
  sku: string;
  available: number;
}>;

type InventorySnapshot = Readonly<{
  version: number;
  lines: ReadonlyArray<StockLine>;
}>;
~~~

**Readonly** giúp ngăn thao tác gán thông thường khi kiểm tra TypeScript, nhưng không tự đóng băng object runtime. Ta dùng factory để xác thực và sao chép dữ liệu đi vào.

~~~typescript
function createInventorySnapshot(
  inputLines: ReadonlyArray<StockLine>
): InventorySnapshot {
  const seen = new Set<string>();

  const lines = inputLines.map(line => {
    if (typeof line.sku !== "string" ||
        line.sku.trim() === "") {
      throw new Error("INVALID_SKU");
    }

    if (seen.has(line.sku)) {
      throw new Error("DUPLICATE_SKU");
    }
    seen.add(line.sku);

    if (!Number.isSafeInteger(line.available) ||
        line.available < 0) {
      throw new RangeError("INVALID_AVAILABLE");
    }

    return Object.freeze({
      sku: line.sku,
      available: line.available
    });
  });

  return Object.freeze({
    version: 0,
    lines: Object.freeze(lines)
  });
}
~~~

Trong cấu trúc ví dụ, từng StockLine chỉ chứa **string/number**. Factory tạo bản sao mỗi dòng, đóng băng từng dòng, mảng và root, nhờ đó không chia sẻ một StockLine mutable từ caller.

**Giới hạn:** nếu dữ liệu đến từ **JSON/unknown**, adapter phải xác thực dạng object/mảng trước khi gọi factory. Kiểu tham số TypeScript không tự kiểm tra null hoặc dữ liệu JavaScript sai cấu trúc tại runtime. Factory trên chỉ mô tả phần bất biến sau khi dữ liệu có đúng hình dạng đầu vào.

## 5. Phương án A: snapshot bất biến, sao chép mảng khi cập nhật

Ta dùng hàm thuần nhận snapshot và trả snapshot mới, không thay state cũ.

~~~typescript
function reserveImmutable(
  snapshot: InventorySnapshot,
  sku: string,
  quantity: number
): InventorySnapshot {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new RangeError("INVALID_QUANTITY");
  }

  const index = snapshot.lines.findIndex(
    line => line.sku === sku
  );
  if (index < 0) {
    throw new Error("SKU_NOT_FOUND");
  }

  const current = snapshot.lines[index];
  if (current.available < quantity) {
    throw new Error("INSUFFICIENT_STOCK");
  }

  const nextVersion = snapshot.version + 1;
  if (!Number.isSafeInteger(nextVersion)) {
    throw new RangeError("VERSION_OVERFLOW");
  }

  const nextLines = snapshot.lines.slice();
  nextLines[index] = Object.freeze({
    sku: current.sku,
    available: current.available - quantity
  });

  return Object.freeze({
    version: nextVersion,
    lines: Object.freeze(nextLines)
  });
}
~~~

Ở mỗi cập nhật, hàm:

1. Kiểm tra quantity và điều kiện đủ hàng.
2. Tìm dòng theo SKU bằng **findIndex: O(N)**.
3. Sao chép mảng tham chiếu bằng **slice: O(N)**.
4. Tạo **một StockLine mới**, giữ các StockLine khác qua chia sẻ bất biến.
5. Trả snapshot với version mới; không sửa snapshot cũ.

**Tổng độ phức tạp theo N là O(N)**. Nếu dùng hàm này K lần liên tiếp trên cùng một giỏ lớn, tổng thời gian có thể tỷ lệ với **O(KN)**. Nếu mỗi snapshot cũ được giữ lại, bộ nhớ cho K mảng cũng có thể tăng đáng kể.

### 5.1. Lợi ích của phương án A

- **Snapshot trước–sau dễ so sánh:** có thể log version, replay hoặc kiểm thử từng lần thay đổi.
- **Reader không bị thay dữ liệu ngầm:** caller đang giữ snapshot cũ vẫn thấy số lượng cũ.
- **Tác dụng phụ rõ:** hàm reserveImmutable chỉ tính kết quả; việc lưu hoặc phát event ở ngoài.
- **Dễ kiểm thử các bất biến:** với đầu vào hợp lệ, đầu ra phải có tổng hợp lệ và SKU được cập nhật đúng.

### 5.2. Giá phải trả

- Copy mảng và tìm kiếm tuyến tính ở **mỗi lần** đặt chỗ.
- Nếu caller giữ lịch sử nhiều phiên bản, lượng array backing storage giữ sống tăng.
- GC phải xử lý nhiều mảng và object mới; tần suất và chi phí thật tùy runtime.
- Trong hệ thống thay đổi nhiều SKU trên mỗi request, nhiều lần gọi hàm có thể tạo nhiều phiên bản trung gian không cần thiết.

Phương án này vẫn rất hợp lý nếu tập dữ liệu nhỏ, số cập nhật ít, cần snapshot/undo hoặc dễ kiểm toán. Không nên khẳng định nó luôn có hiệu năng kém; phải đo bằng workload thực tế.

## 6. Phương án B: mutation được bao bọc trong một chủ sở hữu

Nếu ứng dụng có một bộ nhớ tồn kho làm việc **không cần tạo snapshot sau mỗi thao tác**, có thể giữ dữ liệu mutable ở bên trong một đối tượng có trách nhiệm rõ. Caller không được nhận trực tiếp Map nội bộ.

~~~typescript
class MutableInventoryStore {
  private readonly bySku = new Map<string, number>();
  private version = 0;

  constructor(lines: ReadonlyArray<StockLine>) {
    const validated = createInventorySnapshot(lines);

    for (const line of validated.lines) {
      this.bySku.set(line.sku, line.available);
    }
  }

  reserve(sku: string, quantity: number): void {
    if (!Number.isSafeInteger(quantity) || quantity <= 0) {
      throw new RangeError("INVALID_QUANTITY");
    }

    const current = this.bySku.get(sku);
    if (current === undefined) {
      throw new Error("SKU_NOT_FOUND");
    }

    if (current < quantity) {
      throw new Error("INSUFFICIENT_STOCK");
    }

    if (!Number.isSafeInteger(this.version + 1)) {
      throw new RangeError("VERSION_OVERFLOW");
    }

    // Chỉ thay đổi sau khi mọi điều kiện trong ví dụ đã đạt.
    this.bySku.set(sku, current - quantity);
    this.version += 1;
  }

  availableFor(sku: string): number | undefined {
    return this.bySku.get(sku);
  }

  snapshot(): InventorySnapshot {
    const lines = Array.from(
      this.bySku,
      ([sku, available]) =>
        Object.freeze({ sku, available })
    );

    return Object.freeze({
      version: this.version,
      lines: Object.freeze(lines)
    });
  }
}
~~~

Điểm quan trọng: **Map mutable không được trả trực tiếp qua API**. Phép cập nhật đi qua phương thức reserve, kiểm tra quantity, SKU, tồn kho còn đủ và version. Dữ liệu snapshot trả ra được tạo thành các object mới đã freeze.

### 6.1. Khi nào cách này có lợi?

- **Lookup/update theo SKU:** Map có chi phí kỳ vọng gần **O(1)** ở điều kiện thông thường; không phải duyệt và copy cả N dòng cho mỗi cập nhật.
- **Không cần lịch sử sau từng ghi:** nếu chỉ thỉnh thoảng xuất snapshot, chi phí O(N) dồn vào thời điểm cần bản sao.
- **Vòng đời dữ liệu rõ:** một component giữ quyền sửa, caller chỉ được truy vấn hoặc ra lệnh thông qua API có validation.

Ví dụ:

~~~typescript
const store = new MutableInventoryStore([
  { sku: "BOOK-1", available: 10 },
  { sku: "PEN-1", available: 20 }
]);

const before = store.snapshot();
store.reserve("BOOK-1", 3);
const after = store.snapshot();

console.log(before.lines[0].available); // 10
console.log(after.lines[0].available);  // 7
console.log(store.availableFor("BOOK-1")); // 7
~~~

Bản snapshot **before** không đổi vì method snapshot tạo bản sao dữ liệu, không lộ Map bên trong.

### 6.2. Cách này không tự giải quyết mọi rủi ro mutable

- Đối tượng **MutableInventoryStore** vẫn là một trạng thái có thể thay đổi. Những tác vụ đọc nó ở các thời điểm khác nhau có thể thấy giá trị khác nhau.
- Nếu phương thức public xuất Map hoặc trả object mutable nội bộ, ranh giới bao bọc sẽ bị phá.
- Nếu hai tiến trình hoặc hai instance độc lập cập nhật cùng tồn kho trong database, validation tại mỗi instance **không đủ ngăn oversell**.
- Nếu phương thức chèn thêm các bước **await** giữa đọc và ghi, cần xem lại tính nhất quán khi có truy cập xen kẽ.
- Chỉ kiểm soát mutation tại tầng memory **không thay thế transaction, cập nhật có điều kiện hoặc versioning** ở tầng dữ liệu bền vững.

**Bài học:** mutation có kiểm soát có thể là một giải pháp bảo trì và hiệu năng tốt. Smell nằm ở **mutation không có chủ sở hữu, bất biến và hợp đồng rõ**.

## 7. Phương án C: bất biến nhưng gom nhiều cập nhật vào một lần sao chép

Giả sử một yêu cầu đặt chỗ gồm K dòng hàng trên cùng snapshot. Gọi reserveImmutable K lần sẽ copy mảng N phần tử **K lần**. Nếu toàn bộ yêu cầu cần thành công hoặc thất bại như một đơn vị, ta có thể **tạo một mảng làm việc rồi xuất đúng một snapshot**.

~~~typescript
type StockReservation = Readonly<{
  sku: string;
  quantity: number;
}>;

function reserveBatch(
  snapshot: InventorySnapshot,
  requests: ReadonlyArray<StockReservation>
): InventorySnapshot {
  if (requests.length === 0) {
    return snapshot;
  }

  const indexes = new Map<string, number>();

  snapshot.lines.forEach((line, index) => {
    indexes.set(line.sku, index);
  });

  // Chỉ copy mảng một lần.
  const nextLines = snapshot.lines.slice();

  for (const request of requests) {
    if (!Number.isSafeInteger(request.quantity) ||
        request.quantity <= 0) {
      throw new RangeError("INVALID_QUANTITY");
    }

    const index = indexes.get(request.sku);
    if (index === undefined) {
      throw new Error("SKU_NOT_FOUND");
    }

    const current = nextLines[index];
    if (current.available < request.quantity) {
      throw new Error("INSUFFICIENT_STOCK");
    }

    nextLines[index] = Object.freeze({
      sku: current.sku,
      available: current.available - request.quantity
    });
  }

  const version = snapshot.version + 1;
  if (!Number.isSafeInteger(version)) {
    throw new RangeError("VERSION_OVERFLOW");
  }

  return Object.freeze({
    version,
    lines: Object.freeze(nextLines)
  });
}
~~~

**Ý nghĩa của ví dụ:**

- Chỉ mục SKU được xây **một lần O(N)**.
- Mảng được copy **một lần O(N)**.
- K yêu cầu thực hiện lookup trong Map theo kỳ vọng **O(1)** mỗi yêu cầu.
- Tổng xu hướng là **O(N + K)**, thay vì O(KN) nếu K lần copy mảng.
- Nếu cùng SKU xuất hiện nhiều lần trong requests, lần tiếp theo dùng giá trị đã giảm trong **nextLines**, không dùng số lượng cũ ở snapshot.
- Nếu một yêu cầu sai, hàm ném lỗi trước khi trả về. **snapshot cũ không bị sửa**, và mảng làm việc cục bộ không được xuất ra ngoài.

Lưu ý: đây là **tính nguyên tử của hàm thuần ở mức kết quả trả về**, không phải transaction database. Nếu caller đã thực hiện I/O giữa các lần cập nhật hoặc có nhiều tiến trình cùng ghi phiên bản mới, vẫn cần cơ chế nhất quán bên ngoài.

### 7.1. Batch giúp gì và đánh đổi gì?

Đưa K thay đổi vào cùng một đợt giảm số lần sao chép, nhưng tạo một **đơn vị thành công/thất bại** lớn hơn. Điều này phù hợp khi người dùng đặt một đơn hàng nhiều dòng cần xử lý chung. Nó không phù hợp nếu hợp đồng yêu cầu **mỗi dòng là một giao dịch độc lập**, chấp nhận một số thành công và một số thất bại.

Nếu yêu cầu nghiệp vụ cần kết quả theo từng dòng, phải thiết kế rõ **partial success**, thứ tự xử lý và rollback; không dùng batch chỉ vì nhanh hơn.

## 8. Structural sharing sâu hơn: không phải sao chép mảng N phần tử mỗi lần

Ở ví dụ reserveImmutable, các **StockLine object** không đổi được chia sẻ, nhưng container mảng vẫn được copy toàn bộ. Đối với tập dữ liệu lớn, có thể cân nhắc cấu trúc hỗ trợ **structural sharing theo đường cập nhật**:

~~~text
Trước khi cập nhật:                     Sau khi cập nhật:
          Root A                              Root B
        /        \                          /        \
    Nhánh 1    Nhánh 2                  Nhánh 1     Nhánh 2'
      / \        / \                     / \          / \
     ...        ...                      ...         ...
                ↑                        ↑
      các nhánh không đổi được chia sẻ giữa hai phiên bản
~~~

Trong cây cân bằng hoặc persistent map phù hợp, cập nhật một phần tử thường tạo các nút trên đường từ root tới phần tử đó, còn các nhánh không đổi được dùng chung. Chi phí có thể ở mức **O(log N)** thay vì copy toàn bộ N tham chiếu.

### 8.1. Nhưng không phải “structural sharing” nào cũng giống nhau

- **Copy array + chia sẻ phần tử:** O(N) cho container.
- **Persistent tree/map có chia sẻ nút:** thường cập nhật theo chiều cao cây; phụ thuộc implementation.
- **Copy-on-write:** chỉ clone khi cần tách dữ liệu đang được chia sẻ; hiệu quả tùy ranh giới và tỷ lệ ghi.
- **Immutable collection chuyên dụng:** có thể tối ưu batch hoặc các thao tác tạm thời (transient/withMutations) theo API thư viện.
- **ReadonlyMap trong TypeScript:** chỉ hạn chế phương thức mutating thông qua kiểu của tham chiếu đó; **không phải persistent map** và không bảo vệ khi còn alias mutable.

Đừng đổi sang thư viện persistent data structures chỉ vì lý thuyết O(log N). Các thư viện có chi phí phụ thuộc, bundle size, bộ nhớ/nút, serialization và kỹ năng bảo trì. Hãy so sánh với workload, kích thước và yêu cầu của sản phẩm.

## 9. Đọc nhiều, ghi nhiều, hay cần lịch sử? Ba nhu cầu khác nhau

### 9.1. Workload đọc nhiều, ghi ít

Một bảng cấu hình được tải một lần rồi đọc liên tục phù hợp với **snapshot bất biến**. Sao chép khi có cập nhật hiếm có thể không đáng kể; reader không phải lo dữ liệu thay đổi ngầm.

**Ví dụ:** snapshot biểu phí đang có hiệu lực, phiên bản cấu hình đã duyệt, dữ liệu được phát tới nhiều worker đọc.

### 9.2. Workload ghi nhiều, snapshot ít

Một bộ đếm, bộ đệm hoặc bảng tồn kho làm việc cập nhật rất thường xuyên có thể hợp với **mutation được đóng gói** và chỉ xuất snapshot khi cần. Phải kiểm soát alias, validation, transaction và tính nhất quán.

**Ví dụ:** trạng thái trung gian của thuật toán tối ưu hóa, bộ đếm số sự kiện trong một process, cache được quản lý trong một component.

### 9.3. Cần nhiều phiên bản đồng thời

Một trình soạn thảo có undo/redo hoặc hệ thống kiểm toán muốn tái hiện trạng thái cũ có nhu cầu mạnh về **immutable versions**. Nếu số phiên bản lớn, copy toàn bộ ở mỗi lần cập nhật thường tạo áp lực bộ nhớ. Khi đó structural sharing, event log kèm snapshot định kỳ hoặc mô hình khác có thể đáng cân nhắc.

**Ví dụ:** lịch sử chỉnh sửa văn bản, phiên bản cấu hình, tính toán lại trạng thái từ sự kiện.

### 9.4. Ma trận lựa chọn ban đầu

| Nhu cầu chính | Điểm xuất phát đáng thử | Điều phải kiểm tra |
| --- | --- | --- |
| State nhỏ, cần dễ hiểu và giữ bản cũ. | Immutable record + copy có kiểm soát. | Tốc độ copy và khả năng bị alias vào dữ liệu lồng. |
| State lớn, update nhiều, không cần lịch sử mỗi lần. | Mutation bao bọc sau API có validation. | Không lộ state, transaction/concurrency, test bất biến. |
| State lớn, giữ nhiều version. | Persistent data structure hoặc snapshot + event log. | Memory retention, serialize, truy cập theo khóa, độ trễ. |
| Một request có nhiều cập nhật liên quan. | Batch + tạo snapshot cuối. | Atomicity theo nghiệp vụ, ưu tiên lỗi, partial success. |
| Biên tích hợp với dữ liệu không đáng tin. | Parse/validate rồi tạo state hợp lệ. | Kiểu runtime, schema, lỗi, đơn vị và hợp đồng. |
| Hot path và ràng buộc memory nghiêm ngặt. | Benchmark các phương án và tối ưu cấu trúc dữ liệu. | p95/p99, GC, cấp phát, workload thực tế. |

Ma trận chỉ là **giả thuyết khởi đầu**. Cần đo trước khi khẳng định phương án nào tốt hơn trong runtime và hệ thống đang dùng.

## 10. Một phép đo hiệu năng đáng tin cần những gì?

Hiệu năng không chỉ là thời gian chạy một lần trên máy phát triển. Đặc biệt với JavaScript/TypeScript, kết quả có thể thay đổi theo **JIT warm-up, GC, loại object, kích thước heap, hệ điều hành, CPU, nền tảng triển khai và tần suất cấp phát**.

### 10.1. Chọn workload đại diện

Trước khi benchmark, ghi ra:

- **N:** số SKU hiện có ở các mức nhỏ, trung bình và lớn tương ứng sản phẩm.
- **K:** số cập nhật trong một yêu cầu và số yêu cầu mỗi giây.
- **Phân bố truy cập:** SKU được chọn ngẫu nhiên hay tập trung vào một nhóm nóng?
- **Read/write ratio:** ví dụ đọc số lượng nhiều hơn cập nhật, hoặc ngược lại.
- **Retention:** có giữ version cũ không, giữ bao lâu và bao nhiêu?
- **Kích thước record:** chỉ string/number hay lồng nhiều object?
- **Điều kiện chạy:** Node/browser, giới hạn heap, concurrency, cơ chế lưu trữ.
- **SLO:** ngưỡng p95/p99, throughput, bộ nhớ đỉnh và phạm vi chấp nhận được.

Những con số ví dụ trong kế hoạch thí nghiệm **không phải kết quả benchmark** và không được trình bày như đo đạc thực tế.

### 10.2. Kịch bản benchmark minh họa

~~~text
Với các kích thước N đại diện của sản phẩm:
  1. Dựng dữ liệu cùng giá trị, kiểm tra tính hợp lệ.
  2. Khởi động/warm-up cùng một cách cho từng phương án.
  3. Chạy cùng chuỗi thao tác đọc và đặt chỗ hợp lệ.
  4. So sánh:
      A. reserveImmutable (copy array mỗi cập nhật)
      B. MutableInventoryStore.reserve (mutation trong lớp)
      C. reserveBatch (gom K cập nhật thành một snapshot)
      D. Persistent map (nếu đã có nhu cầu thực)
  5. Ghi:
      throughput, p50, p95, p99 latency,
      phân bổ bộ nhớ, heap peak, GC pause,
      CPU và số snapshot còn sống.
  6. Lặp độc lập nhiều lượt, đối chiếu kết quả nghiệp vụ.
~~~

Phải **so cùng hành vi**. Nếu A tạo snapshot sau mỗi ghi còn B không tạo snapshot, B tự nhiên làm ít việc hơn. Để kết luận công bằng, cần một kịch bản yêu cầu **cùng số snapshot** hoặc ghi rõ đây là so sánh hai hợp đồng khác nhau.

Cũng cần phân biệt **cost của tạo state** với **cost của serialization/DB/network**. Nếu phần lớn độ trễ đến từ truy vấn database, tối ưu clone mảng vài microsecond (nếu có) có thể không cải thiện độ trễ người dùng đáng kể.

### 10.3. Theo dõi phân phối, không chỉ trung bình

**Thời gian trung bình** có thể che một số request bị chậm do GC, clone object lớn hoặc contention. Với dịch vụ có SLO, **p95/p99** và **độ trễ đuôi** thường quan trọng. Nhưng việc lấy p99 từ một số mẫu quá ít sẽ không ổn định; cần đủ số lần đo và ghi rõ phương pháp.

Các thước đo nên đặt trong bối cảnh:

| Thước đo | Giúp trả lời |
| --- | --- |
| **Throughput** | Hệ thống xử lý được bao nhiêu thao tác/request theo tải? |
| **p50/p95/p99** | Phần lớn và phần đuôi request chậm ra sao? |
| **Allocation rate** | Mỗi thao tác tạo bao nhiêu dữ liệu cần GC? |
| **Heap peak / live heap** | Bao nhiêu bộ nhớ đang cần, nhất là khi giữ nhiều snapshot? |
| **GC frequency/pause** | Thu gom rác ảnh hưởng thời gian phản hồi thế nào? |
| **CPU time** | Copy/validate chiếm bao nhiêu công việc tính toán? |
| **Correctness counters** | Có lỗi bất biến, lost update hoặc dữ liệu sai không? |

### 10.4. Những sai lầm của microbenchmark

1. Đo quá ít vòng, để **JIT warm-up** làm lệch số liệu.
2. Không sử dụng kết quả tính toán, khiến mã bị tối ưu hoặc phép đo không phản ánh công việc thật.
3. Khởi tạo dữ liệu trong vùng đo của chiến lược này nhưng ngoài vùng đo của chiến lược khác.
4. Đo B trên dữ liệu đã nóng cache trong khi A chịu chi phí khởi tạo.
5. Chỉ chạy một kích thước N rất nhỏ rồi suy ra sẽ đúng với dữ liệu gấp hàng nghìn lần.
6. Không kiểm tra memory retention nên không thấy nhiều snapshot giữ sống.
7. So hai phương án **khác hợp đồng**: một có snapshot, một chỉ update in-memory.
8. Nhìn vào p99 từ một vài mẫu rồi kết luận chắc chắn.

Không nên tự đặt một “ngưỡng thời gian hợp lý” chung cho mọi dự án. **SLO và profile của chính hệ thống** mới là tiêu chuẩn quyết định.

## 11. Bất biến dữ liệu và tính đúng phải đi trước tối ưu

Chọn một cấu trúc cập nhật nhanh hơn nhưng để rò mutable state hoặc sai số lượng tồn kho không phải cải thiện. Trước khi đo, mỗi phương án phải đáp ứng **cùng hợp đồng**.

### 11.1. Ma trận kiểm thử giá trị và hành vi

| Tình huống | Kết quả mong đợi | Rủi ro được bảo vệ |
| --- | --- | --- |
| Tạo trạng thái có SKU trùng. | Từ chối **DUPLICATE_SKU**. | Không có hai bản ghi cùng khóa trong mô hình minh họa. |
| available âm hoặc không nguyên. | Từ chối **INVALID_AVAILABLE**. | Không tạo tồn kho sai. |
| Đặt chỗ quantity bằng 0, âm hoặc 1,5. | Từ chối **INVALID_QUANTITY**. | Bất biến số lượng yêu cầu. |
| Đặt chỗ SKU không có. | Từ chối **SKU_NOT_FOUND**. | Không tự tạo dòng tồn kho. |
| Đặt chỗ quá available. | Từ chối **INSUFFICIENT_STOCK**. | Không tạo số lượng âm. |
| Đặt chỗ hợp lệ. | available giảm đúng, version tăng một. | Đúng quyết định miền. |
| Thao tác lỗi. | State và version không đổi. | Tránh cập nhật một phần. |
| Snapshot immutable sau cập nhật. | Snapshot cũ vẫn có giá trị cũ. | Bảo vệ quyền đọc lịch sử. |
| Batch nhiều yêu cầu cùng SKU. | Tính trừ theo thứ tự đã định và chặn khi thiếu. | Không dùng lại giá trị trước đó. |
| Batch có một yêu cầu sai. | Không trả snapshot mới; input giữ nguyên. | Tính toàn vẹn ở mức hàm thuần. |
| Version tới giới hạn safe integer. | Từ chối VERSION_OVERFLOW. | Không mất độ chính xác phiên bản. |

Với hệ thống thật, cần xác định thứ tự lỗi khi đồng thời có **quantity sai** và **SKU không tồn tại**; các ví dụ chọn kiểm tra quantity trước. Đừng âm thầm đổi ưu tiên lỗi trong lúc refactor nếu caller phụ thuộc vào hợp đồng ấy.

### 11.2. Test snapshot bất biến trước và sau

~~~typescript
describe("immutable inventory snapshots", () => {
  it("does not mutate the original snapshot", () => {
    const before = createInventorySnapshot([
      { sku: "BOOK-1", available: 10 },
      { sku: "PEN-1", available: 20 }
    ]);

    const after = reserveImmutable(
      before,
      "BOOK-1",
      3
    );

    expect(before.version).toBe(0);
    expect(after.version).toBe(1);
    expect(before.lines[0].available).toBe(10);
    expect(after.lines[0].available).toBe(7);

    // Phần tử không đổi được chia sẻ an toàn.
    expect(before.lines[1]).toBe(after.lines[1]);
  });

  it("rejects insufficient stock without changing input", () => {
    const before = createInventorySnapshot([
      { sku: "BOOK-1", available: 2 }
    ]);

    expect(() =>
      reserveImmutable(before, "BOOK-1", 3)
    ).toThrow("INSUFFICIENT_STOCK");

    expect(before.lines[0].available).toBe(2);
    expect(before.version).toBe(0);
  });
});
~~~

Đây là ví dụ test theo cú pháp Jest/Vitest. Test quan trọng là **snapshot cũ không đổi**. Phép kiểm tra cùng tham chiếu cho phần tử không đổi là đặc điểm của implementation bằng structural sharing, không phải điều kiện bắt buộc của mọi mô hình bất biến.

### 11.3. Test mutation được bao bọc

~~~typescript
describe("controlled mutable inventory", () => {
  it("updates through a guarded method", () => {
    const store = new MutableInventoryStore([
      { sku: "BOOK-1", available: 10 }
    ]);

    const before = store.snapshot();
    store.reserve("BOOK-1", 3);
    const after = store.snapshot();

    expect(store.availableFor("BOOK-1")).toBe(7);
    expect(before.lines[0].available).toBe(10);
    expect(after.lines[0].available).toBe(7);
    expect(after.version).toBe(before.version + 1);
  });

  it("does not update state after rejection", () => {
    const store = new MutableInventoryStore([
      { sku: "BOOK-1", available: 2 }
    ]);

    const before = store.snapshot();

    expect(() => store.reserve("BOOK-1", 3))
      .toThrow("INSUFFICIENT_STOCK");

    expect(store.snapshot()).toEqual(before);
  });
});
~~~

Một thiết kế mutable có chủ sở hữu vẫn có thể vượt qua **test hợp đồng giống mô hình bất biến**. Khác biệt về cấu trúc triển khai không nhất thiết tạo khác biệt về hành vi quan sát được.

### 11.4. Test batch có trường hợp sai ở giữa

~~~typescript
it("does not publish partial batch results", () => {
  const before = createInventorySnapshot([
    { sku: "BOOK-1", available: 10 },
    { sku: "PEN-1", available: 1 }
  ]);

  expect(() => reserveBatch(before, [
    { sku: "BOOK-1", quantity: 3 },
    { sku: "PEN-1", quantity: 2 }
  ])).toThrow("INSUFFICIENT_STOCK");

  expect(before.lines[0].available).toBe(10);
  expect(before.lines[1].available).toBe(1);
  expect(before.version).toBe(0);
});
~~~

Điều này chứng minh **hàm thuần không xuất bản cập nhật một phần**. Nó **không chứng minh** một lệnh ghi database nhiều dòng đã có transaction hoặc bảo đảm không oversell khi nhiều request đồng thời.

## 12. Khi có nhiều writer: immutable không thay thế kiểm soát đồng thời

Giả sử database lưu tồn kho BOOK-1 = 10. Hai request cùng đọc giá trị 10, một request giữ 7 sản phẩm và request kia giữ 5. Nếu cả hai tạo snapshot mới rồi ghi đè không kiểm tra phiên bản, trạng thái cuối có thể chỉ phản ánh một trong hai lần giữ. Đây là **lost update**, không phải lỗi mà Readonly hay Object.freeze có thể ngăn.

### 12.1. Cập nhật có điều kiện tại tầng lưu trữ

Một ý tưởng phổ biến là thao tác cập nhật chỉ thành công khi tồn kho còn đủ:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

Sau lệnh, application phải kiểm tra **số dòng thực sự cập nhật**, xử lý thất bại và bảo đảm quantity đã được xác thực là số nguyên dương. Đây chỉ là ví dụ điều kiện nghiệp vụ; cú pháp và cơ chế transaction phụ thuộc DB đang dùng.

Nếu thao tác còn phải ghi reservation, audit hay event, có thể cần transaction hoặc mô hình đồng bộ khác để bảo đảm các nghĩa vụ đi cùng nhau. Không được suy rằng một câu lệnh SQL đơn lẻ giải quyết toàn bộ nghiệp vụ nhiều bảng.

### 12.2. Optimistic concurrency với version

Một phương án khác là mang **version** của state đọc lên và chỉ ghi nếu version vẫn bằng kỳ vọng:

~~~sql
UPDATE inventory_snapshots
SET payload = :newPayload,
    version = version + 1
WHERE inventory_id = :inventoryId
  AND version = :expectedVersion;
~~~

Nếu không có dòng nào được cập nhật, cần xử lý xung đột theo chính sách: đọc lại, tính lại và thử có giới hạn, hoặc trả kết quả cho caller. Không nên tự động retry vô hạn; với side effect không idempotent, cần thiết kế riêng.

### 12.3. Ba loại an toàn khác nhau

| Loại an toàn | Cơ chế điển hình | Không đảm bảo điều gì? |
| --- | --- | --- |
| **Không sửa snapshot cũ** | Immutable value + sao chép/structural sharing. | Không tự ngăn lost update ở database. |
| **Không cho caller sửa state nội bộ** | Encapsulation + method có validation. | Không tự ngăn nhiều instance cùng ghi. |
| **Tính nhất quán giữa các writer** | Conditional update, version, transaction/lock phù hợp. | Không thay thế xác thực dữ liệu và hợp đồng nghiệp vụ. |

Một thiết kế tốt có thể kết hợp cả ba: mutable cache cục bộ để hiệu năng, snapshot bất biến để giao tiếp, và transaction/version ở nguồn dữ liệu thật.

## 13. Không phải mọi công việc đều cần sao chép state

### 13.1. Mutation cục bộ trong thuật toán thuần

Một hàm có thể dùng **mảng mutable làm bộ đệm riêng**, không cho mảng đó thoát ra ngoài, rồi trả một kết quả đã hoàn tất. Từ góc nhìn caller, hàm vẫn có thể là **thuần** nếu cùng đầu vào cho cùng kết quả và không làm thay đổi bất kỳ trạng thái nào bên ngoài.

~~~typescript
function sortedSkuList(
  input: ReadonlyArray<string>
): ReadonlyArray<string> {
  const working = [...input];
  working.sort();

  return Object.freeze(working);
}
~~~

**working.sort()** là mutation, nhưng chỉ tác động lên mảng mới do hàm sở hữu. **input** không bị sửa, và đầu ra là một mảng mới. Đây là cách cân bằng phổ biến: dùng mutation **trong ranh giới cục bộ** để xử lý hiệu quả, nhưng giữ hợp đồng bất biến **ở ranh giới hàm**.

Trong ví dụ, dữ liệu là string nguyên thủy. Nếu các phần tử là object mutable, chỉ sao chép mảng không tự cách ly việc sửa các object ấy.

### 13.2. Buffer, streaming và mảng lớn

Đối với luồng sự kiện, hình ảnh, dữ liệu số hoặc network buffers, sao chép mỗi chunk sau mỗi thao tác có thể gây allocation lớn. Buffer được quản lý theo quyền sở hữu, pool có vòng đời rõ và API chỉ đọc có thể phù hợp hơn.

Tuy nhiên, nếu một buffer được trả về cho consumer trong khi producer vẫn ghi vào cùng vùng nhớ, có thể xảy ra dữ liệu bị thay đổi ngầm. Cần xác định **ownership transfer**, copy ở biên hoặc cơ chế đồng bộ khi có chia sẻ thực sự.

### 13.3. Cache được quản lý

Cache vốn thường mutable: key được thêm, entry hết hạn, thống kê hit/miss thay đổi. Không nhất thiết biến cache thành persistent data structure. Điều quan trọng là cache **không trở thành nguồn sự thật duy nhất cho một bất biến nghiệp vụ không được bảo vệ** và không để caller sửa giá trị cache bằng một tham chiếu ngoài ý muốn.

## 14. Các cạm bẫy khi đổi sang immutable data

### 14.1. Clone sâu toàn bộ ở mỗi thao tác

Nếu một yêu cầu chỉ đổi một dòng mà chương trình deep clone hàng trăm nghìn dòng, chi phí có thể không tương xứng. Hãy xem copy theo đường cập nhật, structural sharing, batch hoặc mutation nội bộ có kiểm soát.

### 14.2. Dùng spread rồi tưởng mọi dữ liệu đã bất biến

~~~typescript
const next = { ...previous };
// Nếu previous.items là mảng mutable, next.items vẫn có thể chia sẻ nó.
~~~

Spread chỉ clone tầng ngoài. Cần hiểu đồ thị tham chiếu, cấu trúc con được phép chia sẻ và cách chặn mutation từ những alias cũ.

### 14.3. Đóng băng một Map rồi coi nó không thể đổi

**Object.freeze(map)** không biến cấu trúc nội tại của Map thành immutable collection. **ReadonlyMap** cũng chỉ là giới hạn kiểu tĩnh khi dùng tham chiếu tương ứng. Để bảo vệ snapshot, có thể chuyển Map thành dữ liệu chỉ đọc đã copy hoặc dùng persistent map thích hợp.

### 14.4. Tối ưu một helper mà bỏ qua chi phí cập nhật hàng loạt

Mỗi lần copy O(N) có thể chấp nhận được khi chỉ một cập nhật, nhưng K lần gọi liên tiếp có thể tạo O(KN) công việc. Đánh giá **đơn vị request** và việc batch trước khi kết luận chỉ từ một lần gọi.

### 14.5. Cho rằng mutable nhanh hơn trong mọi trường hợp

Mutation có thể tránh copy, nhưng nếu phải khóa, đồng bộ, snapshot thường xuyên, theo dõi dirty state và xử lý bug alias, chi phí toàn hệ thống có thể lớn hơn. Chỉ đo một hàm update không phản ánh đúng tổng chi phí.

### 14.6. Cho rằng immutable tự giải quyết concurrency

Hai writer tạo hai bản snapshot hợp lệ từ cùng version rồi ghi đè vẫn có thể gây lost update. Cần điều kiện ghi và quản lý version ở nguồn dữ liệu bền vững.

### 14.7. Đổi toàn bộ mô hình dữ liệu ngay khi thấy smell

Một refactor toàn hệ thống có thể làm đổi serialization, chữ ký công khai, thứ tự lỗi, cache behavior, identity và hợp đồng cập nhật. Nên **thu hẹp phạm vi** tới rủi ro đã xác nhận và đo từng bước.

### 14.8. Dùng benchmark không kiểm tra đúng/sai

Một phương án nhanh hơn vì bỏ validation hoặc không tạo snapshot mà caller yêu cầu **không phải tối ưu hợp lệ**. Test kết quả, invariants và hợp đồng trước khi so thời gian.

## 15. Cân nhắc liên hệ với những code smell khác

| Code smell | Khi nào có liên quan đến quyết định mutable/immutable? |
| --- | --- |
| **Large Class** | Một store mutable gánh cả validation, pricing, persistence và event có thể có quá nhiều lý do thay đổi. |
| **Long Method** | Một hàm cập nhật vừa clone cấu trúc, kiểm tra tồn kho, truy vấn DB và gửi email dễ khó theo dõi. |
| **Duplicate Code** | Mỗi caller tự copy và cập nhật state theo quy tắc riêng, có thể dẫn đến sai lệch bất biến. |
| **Feature Envy** | Một helper ngoài liên tục sửa các trường mà owner dữ liệu nên kiểm soát; nhưng adapter có thể đọc snapshot để chuyển đổi hợp lệ. |
| **Shotgun Surgery** | Khi đổi cấu trúc state phải sửa nhiều nơi vì ai cũng phụ thuộc trực tiếp vào mảng mutable. |
| **Data Class** | Một đối tượng chỉ chứa trường với setter công khai có thể khiến quyết định nghiệp vụ bị đẩy ra ngoài. |
| **Primitive Obsession** | available, quantity, version là number thô; có thể cần kiểm tra hoặc loại riêng nếu lỗi đơn vị/vai trò xuất hiện. |

Đừng làm một cấu trúc immutable trở nên phức tạp quá mức chỉ để khắc phục một dấu hiệu, rồi tạo vấn đề khác: API nhiều tầng, copy quá lớn hoặc policy rải rác. Tập trung vào **quyền sở hữu dữ liệu và chi phí thay đổi thực tế**.

## 16. Quy trình ra quyết định và refactoring từng bước

### Bước 1 — Ghi lại lỗi/rủi ro hiện tại

Ví dụ: caller A giữ tham chiếu tới sharedStock trong khi caller B sửa cùng mảng, làm số lượng trên báo cáo cũ thay đổi. Ghi tình huống tái hiện và test tương ứng. Không dừng ở nhận xét “mã có nhiều phép gán”.

### Bước 2 — Xác định các ranh giới cần bảo vệ

Hỏi thành phần nào được sửa state, thành phần nào chỉ đọc, có snapshot cần giữ lịch sử hay không, và đâu là dữ liệu nguồn sự thật. Kiểm tra các đường serialization và side effect.

### Bước 3 — Ghi hợp đồng trước khi thay đổi

Xác định SKU duy nhất, available không âm, reserve quantity dương, lỗi khi thiếu hàng, version và quyền đọc snapshot. Viết test cho giá trị biên và các đường vào quan trọng.

### Bước 4 — Đo workload và thiết lập tiêu chí hiệu năng

Thu thập N, K, read/write ratio, kích thước record, số phiên bản còn sống, p95/p99, throughput và memory budget. Nếu chưa có dữ liệu, không dự đoán rằng deep clone chắc chắn đủ nhanh hoặc mutable chắc chắn cần thiết.

### Bước 5 — Thử phương án nhỏ nhất sửa được rủi ro

Nếu lỗi chỉ do mảng bị chia sẻ, có thể **copy ở biên** hoặc ẩn quyền ghi vào owner. Nếu cần lịch sử, thử immutable snapshot với structural sharing. Nếu K cập nhật trên một request, thử batch. Không đổi mọi module nếu chưa cần.

### Bước 6 — Đảm bảo cùng hành vi và kiểm tra concurrency

Chạy test bất biến, đầu vào sai, phiên bản cũ, event/audit và hợp đồng lưu trữ. Với nhiều writer, xác minh conditional update/versioning hay transaction. Đừng dùng hiệu năng để biện minh cho bỏ qua validation.

### Bước 7 — Benchmark trên kịch bản tương đương

Đo latency, throughput, GC, allocation và memory peak. So các phương án trong điều kiện cùng công việc; báo cả giới hạn của phép đo và độ biến thiên.

### Bước 8 — Quyết định giữ, đơn giản hóa hoặc tối ưu sâu

Nếu copy nông với dữ liệu bất biến đã đáp ứng SLO, không cần thư viện persistent phức tạp. Nếu cập nhật nhiều và clone chiếm bottleneck thật, cân nhắc batch, persistent map hoặc mutation được bao bọc. Nếu rủi ro chính là lost update ở DB, sửa concurrency ở tầng lưu trữ thay vì chỉ thay object model.

### Bước 9 — Di chuyển caller và quan sát sau triển khai

Sau khi đổi mô hình, kiểm tra dữ liệu đi qua API/worker/repository, tỷ lệ lỗi, throughput, p95/p99 và heap. Giữ wrapper tương thích nếu cần, rồi gỡ đường cũ có kế hoạch. Đừng tự tuyên bố thành công chỉ vì unit test của helper xanh.

## 17. Bài tập tự đánh giá

### Bài A — Sao chép nông đã an toàn chưa?

~~~typescript
const original = [{ sku: "A", available: 5 }];
const copied = [...original];

copied[0].available = 1;
~~~

**Câu hỏi:** original có còn 5 không? Vì sao?

**Hướng phân tích:** Không. Mảng được copy nhưng phần tử object vẫn dùng chung. Cần sao chép phần tử được sửa hoặc chỉ chia sẻ phần tử đã bảo đảm bất biến.

### Bài B — Một triệu phần tử, một trăm cập nhật

Một cấu trúc mảng có N rất lớn, mỗi cập nhật gọi **slice** rồi thay một phần tử. Một request có K thay đổi trên cùng trạng thái.

**Câu hỏi:** Xu hướng chi phí là gì, và nên thử cải thiện thế nào?

**Hướng phân tích:** Mỗi cập nhật O(N), K lần khoảng O(KN). Có thể batch để copy một lần, dùng chỉ mục phù hợp, persistent collection hoặc mutation bao bọc; nhưng phải giữ cùng hợp đồng phiên bản và xử lý lỗi.

### Bài C — Chỉ có một instance và một writer

Một cache nội bộ dùng Map private, chỉ một component ghi qua API có validation, không lưu lịch sử. Reviewer yêu cầu đổi sang persistent map vì phát hiện **set**.

**Hướng phân tích:** Không đủ bằng chứng về smell. Mutation được bao bọc có thể hợp lý. Kiểm tra alias, concurrency và số lần xuất snapshot, đo bottleneck trước khi đổi.

### Bài D — Nhiều phiên bản lịch sử

Một trình soạn thảo phải giữ 500 phiên bản cùng lúc. Mỗi lần đổi một phần tử, mã tạo một bản sao toàn bộ mảng N tham chiếu và giữ tất cả.

**Hướng phân tích:** Lượng mảng giữ sống có thể tăng theo O(KN). Nên cân nhắc persistent data structures, snapshot thưa + log thay đổi hoặc cách nén lịch sử phù hợp, đo chi phí truy xuất và khôi phục.

### Bài E — ReadonlyMap có bảo vệ runtime không?

Một module công bố **ReadonlyMap<string, number>** nhưng nơi khác giữ tham chiếu mutable tới cùng Map.

**Hướng phân tích:** Không. ReadonlyMap bảo vệ phương thức ghi qua kiểu tham chiếu đó trong TypeScript, không ngăn alias mutable thay Map. Nếu cần snapshot, phải copy hoặc dùng cấu trúc có bất biến thực sự.

### Bài F — Hai request cùng giữ hàng

Cả hai request đọc available = 10; request A giữ 7, B giữ 5. Mỗi request tạo một snapshot bất biến rồi ghi đè database không có kiểm tra version.

**Hướng phân tích:** Vẫn có lost update/oversell. Cần cập nhật có điều kiện, version hoặc transaction phù hợp. Immutable bảo vệ snapshot cũ, không tự bảo vệ consistency giữa writer.

### Bài G — Một benchmark kết luận mutation nhanh hơn

Benchmark so reserveImmutable luôn xuất snapshot với MutableInventoryStore.reserve không gọi snapshot, rồi báo phương án B nhanh hơn nhiều.

**Hướng phân tích:** Đây là hai lượng công việc khác nhau. Nếu yêu cầu mỗi thao tác phải xuất snapshot, phải đo B gồm chi phí snapshot. Nếu yêu cầu chỉ xuất snapshot cuối batch, hãy đo kịch bản đó cho cả hai và ghi rõ hợp đồng.

### Bài H — Một thao tác lỗi sau ba dòng thành công

Một request có bốn dòng, dòng cuối không đủ tồn kho. Mô hình immutable batch dùng mảng làm việc và chỉ trả snapshot khi cả bốn hợp lệ.

**Hướng phân tích:** Snapshot đầu vào không đổi; đó là bảo đảm ở mức hàm thuần. Nhưng nếu đã ghi DB hoặc phát event sau từng dòng, không thể chỉ dựa vào đặc tính hàm để đảm bảo rollback. Cần transaction hoặc cơ chế bù đúng yêu cầu.

### Bài I — Đổi sang deep clone làm test xanh

Một luồng trước đây giữ reference identity của một object qua hai bước, giờ deep clone trước khi gọi service thứ hai. Test nghiệp vụ chỉ so số lượng và vẫn xanh.

**Hướng phân tích:** Cần xác minh hợp đồng về identity, event listener, object đặc biệt và tham chiếu. Deep clone có thể làm đổi quan hệ tham chiếu hoặc hành vi của object tùy kỹ thuật clone. Test cần bảo vệ điều thực sự là hợp đồng, không chỉ một trường số.

## 18. Checklist trước khi phê duyệt đổi mô hình dữ liệu

- **Rủi ro:** Có lỗi alias, mutation rải rác hoặc bất biến bị phá được tái hiện không?
- **Quyền sở hữu:** Ai được phép ghi, ai chỉ đọc? Có lộ reference mutable ra ngoài không?
- **Hợp đồng:** Cần snapshot bất biến sau từng thao tác hay chỉ cuối request?
- **Độ lớn:** N và K trong workload thực tế là bao nhiêu?
- **Lịch sử:** Bao nhiêu phiên bản cùng sống và trong bao lâu?
- **Cấu trúc:** Copy nông có đủ nếu các phần tử bất biến, hay có object lồng có thể sửa?
- **Chi phí:** Copy, cấp phát, GC, p95/p99 và memory peak đã được đo chưa?
- **Phương án:** Có thể batch, dùng persistent structure hoặc ẩn mutation thay vì deep clone toàn bộ không?
- **Đồng thời:** Nguồn lưu trữ có version/transaction/conditional update khi có nhiều writer không?
- **Tính đúng:** Input validation, lỗi, thứ tự xử lý, audit và không xuất trạng thái một phần có được test?
- **Tương thích:** API, serialization, identity và caller cũ có bị thay đổi không?
- **Lợi ích:** Sau refactor, code có dễ hiểu hơn, ít điểm có thể phá bất biến hơn và vẫn đáp ứng SLO không?

Một đề xuất kỹ thuật tốt nên diễn đạt rõ:

> **Vấn đề:** mảng tồn kho được chia sẻ và caller có thể sửa số lượng ngoài validation.  
> **Yêu cầu:** không âm, quantity nguyên dương, nhiều lượt đọc, cập nhật thường xuyên, cần snapshot trước khi xuất báo cáo nhưng không cần lịch sử sau từng ghi.  
> **Ứng viên:** owner quản lý Map mutable private; public API reserve có guard; snapshot sao chép và đóng băng khi xuất. So với immutable snapshot mỗi lần ghi và batch theo request.  
> **Kiểm chứng:** test bất biến, snapshot không đổi, trường hợp lỗi, concurrency của DB và benchmark workload đại diện về p95/p99, allocation và heap.  
> **Tiêu chí:** giảm alias không kiểm soát, cùng kết quả nghiệp vụ, không vượt giới hạn hiệu năng/bộ nhớ.

Nếu việc đo cho thấy copy đơn giản đã đáp ứng yêu cầu, chọn giải pháp ít phức tạp hơn. **Không tối ưu sớm bằng một framework cấu trúc dữ liệu mới chỉ vì có thể nhanh hơn trong giả thuyết.**

## Kết luận

**Mutable Data** đáng sửa khi trạng thái được chia sẻ và thay đổi không kiểm soát, khiến bất biến, snapshot, quyền sở hữu và hành vi khó dự đoán. Đưa toàn bộ dữ liệu sang bất biến có thể cải thiện khả năng suy luận và kiểm thử, nhưng cách triển khai rất quan trọng: **deep clone toàn bộ**, **shallow copy với phần tử bất biến**, **batch**, **persistent structural sharing** và **mutation được bao bọc** có chi phí khác nhau.

Trước khi thay mô hình, hãy xác nhận loại rủi ro cần giải quyết, phạm vi dữ liệu, tần suất đọc/ghi, số phiên bản phải giữ và SLO. Viết test bảo vệ ngữ nghĩa và các đường cạnh tranh cập nhật, rồi đo CPU, bộ nhớ, GC và độ trễ trên workload đại diện. Một **mutable store có quyền ghi rõ và snapshot an toàn** đôi khi tốt hơn một chuỗi clone lớn; ngược lại, **immutable versions** có thể là lựa chọn đúng khi cần lịch sử, so sánh trạng thái và nhiều reader.

**Mục tiêu của refactoring không phải triệt tiêu mọi phép gán hay tối thiểu hóa một microbenchmark, mà là kiểm soát được thay đổi dữ liệu với chi phí phù hợp yêu cầu thực tế, đồng thời giữ các bất biến và hợp đồng nghiệp vụ một cách có thể kiểm chứng.**
