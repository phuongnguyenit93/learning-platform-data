# Nhận diện trạng thái khả biến khó kiểm soát (Mutable Data)

Trong một ứng dụng, việc cập nhật số lượng hàng tồn, thay đổi trạng thái đơn hoặc ghi thêm một phần tử vào giỏ hàng là điều bình thường. Vấn đề không nằm ở chỗ **có dữ liệu thay đổi**; vấn đề xuất hiện khi **không rõ ai được phép thay đổi, thay đổi lúc nào, những đối tượng nào đang chia sẻ cùng dữ liệu và bất biến nào phải luôn đúng**. Đó là trọng tâm của code smell **Mutable Data** — trạng thái khả biến khó kiểm soát.

Ví dụ, một service trả trực tiếp mảng đơn hàng nội bộ. Caller tưởng đang sắp xếp bản sao để hiển thị, nhưng lệnh **sort()** thực chất thay đổi luôn thứ tự mà service lưu giữ. Hoặc hai request cùng sử dụng một biến **currentDiscount**, khiến yêu cầu này vô tình tính theo chính sách của yêu cầu kia. Những lỗi kiểu này thường phụ thuộc thứ tự thao tác và khó tái hiện bằng một test đơn lẻ.

Bài thuộc chương **Dữ liệu khả biến**, trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Ta sẽ nhận diện dấu hiệu bằng ngữ cảnh, đường truyền tham chiếu, test và chỉ số; sau đó xem khi nào dùng đóng gói trạng thái, cập nhật bất biến (*immutable update*), snapshot hoặc điều phối giao dịch. Tư duy chẩn đoán này liên hệ với **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**: không đổi toàn bộ code sang bất biến chỉ vì thấy một từ khóa hoặc một chỉ số lớn.

## 1. Mutable Data là gì, và khi nào thành code smell?

**Dữ liệu khả biến (*mutable data*)** là dữ liệu có trạng thái có thể được cập nhật sau khi tạo. Trong JavaScript/TypeScript, một object có thể thay đổi thuộc tính, một array có thể **push()**, **splice()**, **sort()**, và một **Map** có thể **set()** hoặc **delete()**.

~~~ts
const cart = { items: ["SKU-1"], totalVnd: 100_000 };

cart.totalVnd = 120_000;       // Thay đổi thuộc tính.
cart.items.push("SKU-2");      // Thay đổi mảng bên trong.
~~~

**const** chỉ ngăn gán lại binding **cart**; nó **không** làm object hoặc mảng con bất biến.

Không phải mọi cập nhật là code smell. Một biến đếm trong vòng lặp nhỏ, một builder nội bộ được kiểm soát trong một hàm, hoặc một aggregate có các phương thức cập nhật bảo vệ bất biến đều có thể rõ ràng và an toàn.

| Trường hợp | Mức rủi ro thường gặp | Câu hỏi cần xác minh |
| --- | --- | --- |
| Biến cục bộ, không thoát khỏi hàm | Thường thấp nếu phạm vi và thứ tự rõ ràng | Có callback, closure hoặc tham chiếu bị rò ra ngoài không? |
| Đối tượng mutable có một chủ sở hữu và API cập nhật rõ | Có thể kiểm soát tốt | Mọi lối sửa có bảo vệ cùng bất biến không? |
| Object/mảng được truyền và sửa ở nhiều lớp | Dễ phát sinh **aliasing** | Caller nào nghĩ mình sở hữu dữ liệu? |
| State toàn cục, singleton hoặc cache được nhiều request chia sẻ | Cao hơn nếu mỗi request có thể sửa | Dữ liệu thuộc request hay thuộc cả hệ thống? |
| Trạng thái được kiểm tra rồi thay đổi qua một đoạn bất đồng bộ | Có rủi ro xen kẽ thao tác (*interleaving*) | Hai thao tác có thể cùng vượt qua điều kiện trước khi ghi không? |
| Bản sao dữ liệu được tạo trước khi cập nhật | Có thể làm rõ ownership | Đã sao chép đủ sâu và bảo toàn hợp đồng identity chưa? |

Vì vậy, câu hỏi chẩn đoán không phải **“Có dấu bằng hay phương thức push không?”**, mà là **“Một thay đổi có thể gây ảnh hưởng không dự đoán được ở nơi khác không?”**.

## 2. Ba cơ chế khiến trạng thái trở nên khó kiểm soát

### 2.1. Aliasing — nhiều tham chiếu đến cùng object

Hai biến có thể trỏ tới **cùng một mảng**, không phải hai bản dữ liệu:

~~~ts
const savedItems = ["A", "B"];
const itemsForDisplay = savedItems;

itemsForDisplay.reverse();

console.log(savedItems); // ["B", "A"] — dữ liệu gốc cũng đã đổi.
~~~

Một caller nhìn **itemsForDisplay** tưởng đó là dữ liệu để hiển thị; thực tế lệnh **reverse()** cập nhật object chung. Tên biến không tạo ra bản sao. Muốn tạo một mảng riêng để đảo:

~~~ts
const savedItems = ["A", "B"];
const itemsForDisplay = [...savedItems].reverse();

console.log(savedItems);      // ["A", "B"]
console.log(itemsForDisplay); // ["B", "A"]
~~~

Phép trải mảng (**...**) chỉ sao chép **mảng ở mức ngoài cùng**. Nếu phần tử là object, cả hai mảng vẫn có thể giữ tham chiếu đến cùng phần tử:

~~~ts
const original = [{ sku: "A", quantity: 1 }];
const copy = [...original];

copy[0].quantity = 9;
console.log(original[0].quantity); // 9
~~~

Đừng suy từ việc hai biến có tên khác nhau hoặc hai mảng có tham chiếu khác nhau rằng mọi dữ liệu bên trong đã độc lập.

### 2.2. Không rõ chủ sở hữu quyền cập nhật

Một repository trả trực tiếp **this.orders**, một service cho phép controller thay **status** trên object trả về, và một job nền cũng cập nhật cùng object. Khi đó không có một nơi chịu trách nhiệm rõ cho bất biến hoặc ghi nhận sự thay đổi.

Những dấu hiệu cần tìm:

- Getter trả **Map**, **Set**, array hoặc object mutable nội bộ.
- Setter cho phép thay từng field dù các field phải thay cùng nhau.
- Một object được truyền qua nhiều tầng rồi có nơi **delete**, **sort**, **splice**, **push** hoặc gán thuộc tính.
- Cùng một trạng thái được sao chép vào hai nơi rồi phải đồng bộ thủ công.
- Test của chức năng A phải reset trạng thái mà chức năng B đã sửa.

Quyền sở hữu phải được diễn đạt bằng API và ranh giới trách nhiệm, không chỉ ghi bình luận **“đừng sửa object này”**. Bình luận có thể giúp giải thích hợp đồng, nhưng không thay thế được cơ chế hạn chế quyền cập nhật.

### 2.3. Phụ thuộc vào thứ tự thao tác

Ví dụ, một hàm chạy đúng khi gọi **setDiscount()** trước **calculateTotal()**, nhưng kết quả sai khi thứ tự đảo lại. Đây là dấu hiệu **temporal coupling**: hành vi phụ thuộc lịch sử cập nhật mà chữ ký không thể hiện rõ.

~~~ts
class PriceCalculator {
  private discountPercent = 0;

  setDiscount(percent: number): void {
    this.discountPercent = percent;
  }

  total(priceVnd: number): number {
    return Math.round(
      priceVnd * (100 - this.discountPercent) / 100
    );
  }
}
~~~

Nếu một **PriceCalculator** được dùng chung cho hai request, việc request A đặt tỷ lệ giảm giá có thể ảnh hưởng request B. Một phương thức thuần hơn như **total(priceVnd, discountPercent)** có thể làm phụ thuộc hiển thị ngay tại lời gọi. Tuy nhiên, đổi chữ ký public hoặc cơ chế quản lý phiên tính toán là thay đổi hợp đồng cần đánh giá riêng; không nên gọi mọi thay đổi đó là refactoring thuần túy.

## 3. Dấu hiệu thực tế khi đọc code và điều tra lỗi

| Dấu hiệu | Giả thuyết | Cách thu thập bằng chứng |
| --- | --- | --- |
| Lỗi chỉ xảy ra khi chạy nhiều test cùng nhau | State được chia sẻ hoặc test không cô lập | Đối chiếu vòng đời đối tượng, setup/teardown, test chạy độc lập và chạy xen kẽ |
| Thêm một lần gọi getter khiến giá trị nơi khác đổi | Getter trả tham chiếu mutable | Kiểm tra return type và nơi gọi **push/sort/set** |
| Nhiều setter cập nhật các field liên quan | Bất biến bị chia nhỏ | Lập bảng các trạng thái hợp lệ, đường ghi và transaction boundary |
| Một hàm “đọc dữ liệu” nhưng sửa mảng đầu vào | Phương thức có side effect ẩn | Test đóng băng đầu vào, so sánh snapshot trước/sau |
| Cache hoặc singleton chứa dữ liệu theo request | Rò rỉ trạng thái giữa người dùng | Kiểm tra dependency injection scope, key cache và luồng request |
| Lỗi không tái hiện bằng một request đơn | Có thể có interleaving hoặc thứ tự tác động | Dùng test điều khiển thứ tự Promise, trace và tái hiện với hai thao tác |
| Sửa một field gây lỗi ở nhiều lớp | Trách nhiệm hoặc invariant bị phân tán | Xem caller, lịch sử thay đổi và ranh giới ownership |
| Mỗi nơi dùng một cách clone khác nhau | Không thống nhất chính sách sao chép/identity | Kiểm tra shallow/deep copy, prototype và serialization |

**Tín hiệu không phải bằng chứng đủ:** thấy nhiều lời gọi **push()** chưa chắc có rủi ro nếu mọi mảng đều private; một ứng dụng dùng immutable data cũng có thể vẫn có race condition ở database. Cần đặt giả thuyết và thử tìm trường hợp **bác bỏ** giả thuyết ấy.

## 4. Bất biến và đường ghi: hai thứ cần lập bản đồ

Giả sử hệ thống tồn kho có ba giá trị:

~~~text
onHand   = số lượng thực tế đang có
reserved = số lượng đã giữ cho đơn hàng
available = onHand - reserved

Bất biến: 0 <= reserved <= onHand
~~~

Nếu **onHand** và **reserved** có thể bị cập nhật tùy ý từ nhiều nơi, bất biến có thể bị phá. Một setter cho phép tăng **reserved** mà không kiểm tra **onHand** không an toàn chỉ vì mọi field đều có kiểu **number**.

Để chẩn đoán, lập bảng đường đọc/ghi:

| Thao tác | Đọc gì? | Ghi gì? | Bất biến cần bảo vệ |
| --- | --- | --- | --- |
| **reserve(quantity)** | onHand, reserved | reserved | Không giữ vượt phần còn có |
| **release(quantity)** | reserved | reserved | Không giải phóng vượt lượng đã giữ |
| **restock(quantity)** | onHand | onHand | Số lượng mới hợp lệ, không tràn miền số |
| **snapshot()** | onHand, reserved | Không ghi | Không lộ tham chiếu sửa trạng thái nội bộ |

Sau đó hỏi: **ai được gọi các thao tác này, trong transaction nào, trên instance nào và liệu có nhiều luồng cùng tác động không?** Một API tập trung mọi thao tác cập nhật có thể phù hợp hơn việc cho các caller sửa trực tiếp field.

## 5. Ví dụ chính: từ cập nhật state trực tiếp sang tạo state mới

Ví dụ dưới đây mô tả một **Inventory** lưu trong bộ nhớ của một process. Nó giả định từng thao tác được gọi tuần tự; **chưa** xử lý giao dịch phân tán, nhiều process hoặc interleaving qua **await**. Mục tiêu là cho thấy một refactoring **bảo toàn API** bằng cách thay cách cập nhật private state, chứ không đồng thời sửa nghiệp vụ.

### 5.1. Hợp đồng được giả định trước khi refactor

1. **new Inventory(onHand)** nhận số nguyên an toàn không âm, nếu sai ném **RangeError("INVALID_ON_HAND")**.
2. **reserve(quantity)** nhận số nguyên an toàn dương. Nếu sai ném **RangeError("INVALID_QUANTITY")**; nếu vượt phần còn sẵn ném **Error("INSUFFICIENT_STOCK")**.
3. **release(quantity)** có cùng quy tắc số lượng; nếu giải phóng vượt lượng đã giữ ném **Error("RELEASE_EXCEEDS_RESERVED")**.
4. **restock(quantity)** dùng cùng quy tắc số lượng; nếu tổng mới vượt miền nguyên an toàn ném **RangeError("STOCK_OVERFLOW")**.
5. Mỗi thao tác thành công trả một **snapshot mới** gồm đúng **onHand**, **reserved**, **available**; caller có thể sửa snapshot mà không đổi dữ liệu nội bộ.
6. Khi thao tác lỗi, trạng thái không đổi. Các thao tác không có I/O, event hoặc callback.
7. Những property private không phải hợp đồng công khai; không có reflection/plugin dựa vào tên hay identity của private state.

**Đây là hợp đồng minh họa cho phép so sánh.** Với hệ thống thực tế, tiền điều kiện, mã lỗi, thời điểm ghi và cách xử lý đồng thời phải được lấy từ yêu cầu hiện hữu. Không được âm thầm thay đổi chúng trong một PR chỉ nhằm giảm mutability.

### 5.2. Các kiểu và hàm kiểm tra dùng chung

~~~ts
export type StockSnapshot = Readonly<{
  onHand: number;
  reserved: number;
  available: number;
}>;

type InternalState = {
  onHand: number;
  reserved: number;
};

function assertQuantity(quantity: number): void {
  if (!Number.isSafeInteger(quantity) || quantity <= 0) {
    throw new RangeError("INVALID_QUANTITY");
  }
}
~~~

Các định nghĩa này được dùng cho **cả hai phiên bản thay thế nhau** bên dưới; không đặt cả hai class **Inventory** cùng một module khi thử mã.

### 5.3. Trước: một object private được sửa tại chỗ

~~~ts
export class Inventory {
  private readonly state: InternalState;

  constructor(onHand: number) {
    if (!Number.isSafeInteger(onHand) || onHand < 0) {
      throw new RangeError("INVALID_ON_HAND");
    }
    this.state = { onHand, reserved: 0 };
  }

  snapshot(): StockSnapshot {
    return {
      onHand: this.state.onHand,
      reserved: this.state.reserved,
      available: this.state.onHand - this.state.reserved,
    };
  }

  reserve(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const available = this.state.onHand - this.state.reserved;
    if (quantity > available) {
      throw new Error("INSUFFICIENT_STOCK");
    }
    this.state.reserved += quantity;
    return this.snapshot();
  }

  release(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    if (quantity > this.state.reserved) {
      throw new Error("RELEASE_EXCEEDS_RESERVED");
    }
    this.state.reserved -= quantity;
    return this.snapshot();
  }

  restock(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const nextOnHand = this.state.onHand + quantity;
    if (!Number.isSafeInteger(nextOnHand)) {
      throw new RangeError("STOCK_OVERFLOW");
    }
    this.state.onHand = nextOnHand;
    return this.snapshot();
  }
}
~~~

Phiên bản này **không nhất thiết có lỗi**: state được giữ private và chỉ sửa qua các phương thức kiểm tra bất biến. Tuy vậy, mỗi hàm trực tiếp sửa các thuộc tính của cùng object, nên khi lớp phình ra, một phương thức mới dễ quên kiểm tra bất biến hoặc khiến một đoạn mã đọc thấy trạng thái trung gian. Đó là lý do để **cân nhắc** giới hạn cách cập nhật, nếu các bằng chứng bảo trì ủng hộ.

Lưu ý: **private readonly state** trong TypeScript chỉ cấm gán lại property **state** của lớp; bản thân **state.onHand** và **state.reserved** vẫn có thể thay đổi.

### 5.4. Sau: copy-on-write cho state private

Ta giữ nguyên **Inventory**, constructor, các method và kết quả; chỉ thay phương pháp cập nhật private state. Mỗi thao tác thành công tạo **một object state mới** rồi thay tham chiếu nội bộ:

~~~ts
export class Inventory {
  private state: Readonly<InternalState>;

  constructor(onHand: number) {
    if (!Number.isSafeInteger(onHand) || onHand < 0) {
      throw new RangeError("INVALID_ON_HAND");
    }
    this.state = Object.freeze({ onHand, reserved: 0 });
  }

  snapshot(): StockSnapshot {
    return {
      onHand: this.state.onHand,
      reserved: this.state.reserved,
      available: this.state.onHand - this.state.reserved,
    };
  }

  reserve(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const previous = this.state;
    const available = previous.onHand - previous.reserved;
    if (quantity > available) {
      throw new Error("INSUFFICIENT_STOCK");
    }
    this.state = Object.freeze({
      onHand: previous.onHand,
      reserved: previous.reserved + quantity,
    });
    return this.snapshot();
  }

  release(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const previous = this.state;
    if (quantity > previous.reserved) {
      throw new Error("RELEASE_EXCEEDS_RESERVED");
    }
    this.state = Object.freeze({
      onHand: previous.onHand,
      reserved: previous.reserved - quantity,
    });
    return this.snapshot();
  }

  restock(quantity: number): StockSnapshot {
    assertQuantity(quantity);
    const previous = this.state;
    const nextOnHand = previous.onHand + quantity;
    if (!Number.isSafeInteger(nextOnHand)) {
      throw new RangeError("STOCK_OVERFLOW");
    }
    this.state = Object.freeze({
      onHand: nextOnHand,
      reserved: previous.reserved,
    });
    return this.snapshot();
  }
}
~~~

**Điều gì thay đổi bên trong?** Trước đây một object bị sửa qua các phép **+=**, **-=** và gán thuộc tính. Bây giờ mỗi lần cập nhật tạo một giá trị state mới, giữ các phiên bản trước không bị sửa tại chỗ. **Readonly** hạn chế sửa ở type-check; **Object.freeze()** bảo vệ hai trường số trực tiếp tại runtime trong ví dụ này.

**Điều gì không đổi ở biên?** Constructor, các method, thứ tự kiểm tra lỗi, công thức, bản snapshot mới và dữ liệu trả về. Vì không có caller nào được truy cập private state theo hợp đồng, identity của object nội bộ không phải giá trị cần bảo toàn. **Snapshot vẫn là một object mới, không bị freeze**, giống phiên bản trước; caller có thể sửa bản sao của mình mà không ảnh hưởng inventory.

Đây không phải khẳng định rằng tạo object mới luôn tốt hơn. Nếu state rất lớn, bị cập nhật liên tục hoặc phải dùng object identity ổn định ở một thành phần khác, copy-on-write có thể tăng chi phí hoặc phá hợp đồng. Trước khi áp dụng thực tế phải xác minh mô hình sử dụng và đo nếu có ràng buộc hiệu năng.

### 5.5. Test hợp đồng trước và sau refactoring

Một bộ test Vitest được viết theo **hành vi công khai** và chạy trên từng phiên bản **Inventory**:

~~~ts
import { describe, expect, it } from "vitest";
import { Inventory } from "./inventory";

describe("Inventory public contract", () => {
  it("giữ nguyên kết quả của chuỗi reserve/restock/release", () => {
    const inventory = new Inventory(10);

    expect(inventory.snapshot()).toStrictEqual({
      onHand: 10, reserved: 0, available: 10,
    });
    expect(inventory.reserve(4)).toStrictEqual({
      onHand: 10, reserved: 4, available: 6,
    });
    expect(inventory.restock(3)).toStrictEqual({
      onHand: 13, reserved: 4, available: 9,
    });
    expect(inventory.release(2)).toStrictEqual({
      onHand: 13, reserved: 2, available: 11,
    });
  });

  it("trả snapshot độc lập và giữ snapshot cũ", () => {
    const inventory = new Inventory(5);
    const before = inventory.snapshot();
    const after = inventory.reserve(2);

    expect(before).toStrictEqual({
      onHand: 5, reserved: 0, available: 5,
    });
    expect(after).toStrictEqual({
      onHand: 5, reserved: 2, available: 3,
    });
    expect(before).not.toBe(after);

    const callerCopy = inventory.snapshot() as {
      onHand: number;
      reserved: number;
      available: number;
    };
    callerCopy.onHand = 0; // Chỉ thay bản sao của caller.
    expect(inventory.snapshot().onHand).toBe(5);
  });

  it("không đổi state nếu reserve vượt số còn có", () => {
    const inventory = new Inventory(3);
    const before = inventory.snapshot();

    expect(() => inventory.reserve(4))
      .toThrow("INSUFFICIENT_STOCK");
    expect(inventory.snapshot()).toStrictEqual(before);
  });

  it("không đổi state nếu release vượt lượng đã giữ", () => {
    const inventory = new Inventory(3);

    expect(() => inventory.release(1))
      .toThrow("RELEASE_EXCEEDS_RESERVED");
    expect(inventory.snapshot()).toStrictEqual({
      onHand: 3, reserved: 0, available: 3,
    });
  });

  it("giữ validation và cơ chế báo lỗi", () => {
    expect(() => new Inventory(-1))
      .toThrow(new RangeError("INVALID_ON_HAND"));

    const inventory = new Inventory(3);
    expect(() => inventory.reserve(0))
      .toThrow(new RangeError("INVALID_QUANTITY"));
    expect(() => inventory.restock(Number.NaN))
      .toThrow(new RangeError("INVALID_QUANTITY"));
    expect(inventory.snapshot().available).toBe(3);
  });

  it("không để restock tràn miền số nguyên an toàn", () => {
    const inventory = new Inventory(Number.MAX_SAFE_INTEGER);

    expect(() => inventory.restock(1))
      .toThrow(new RangeError("STOCK_OVERFLOW"));
    expect(inventory.snapshot().onHand)
      .toBe(Number.MAX_SAFE_INTEGER);
  });
});
~~~

**Vì sao không chỉ kiểm tra giá trị cuối?** Nếu một bản refactor vô tình làm sai trạng thái trung gian nhưng tổng cuối vẫn giống, test chỉ nhìn kết quả sau cùng có thể bỏ sót. Vì thế cần test từng thao tác, nhánh lỗi, identity của snapshot và việc caller không sửa được state nội bộ.

**Giới hạn của ví dụ:** test hợp đồng này không chứng minh an toàn đồng thời, vì các method hiện là đồng bộ và chạy trong một process. Việc thêm asynchronous I/O, truy cập database hay nhiều instance đòi hỏi thiết kế bảo vệ tính nguyên tử riêng. Bài viết không khẳng định đã thực thi những test này.

## 6. Readonly, Object.freeze và sao chép: hiểu đúng mức bảo vệ

Các kỹ thuật này khác nhau, không nên dùng thay thế tùy tiện:

| Kỹ thuật | Bảo vệ được gì? | Điều không tự bảo đảm |
| --- | --- | --- |
| **const** | Không gán lại binding biến | Không ngăn sửa thuộc tính/array bên trong |
| **Readonly<T>** của TypeScript | Không gán lại các property được đánh dấu readonly ở type-check | Không tạo bảo vệ runtime; lồng nhau không mặc nhiên deep readonly |
| **readonly T[]** | Hạn chế thao tác sửa array theo type system | Không đóng băng phần tử object hoặc alias runtime |
| **Object.freeze(object)** | Ngăn sửa trực tiếp các property của chính object tại runtime theo semantics JavaScript | Làm bất biến sâu toàn bộ đồ thị object; có ràng buộc riêng với Map/Set và nhiều kiểu built-in |
| **[...array]**, **{...object}** | Sao chép lớp ngoài cùng | Không tự clone object con |
| **structuredClone(value)** | Có thể clone sâu nhiều dạng dữ liệu được hỗ trợ | Không hỗ trợ mọi giá trị như function; có khác biệt với prototype/class và resource; không giải quyết transaction |
| **API không lộ trạng thái + cập nhật có kiểm soát** | Tập trung nơi ghi và bất biến | Không tự bảo đảm concurrency giữa nhiều process |

Ví dụ **freeze nông**:

~~~ts
const order = Object.freeze({
  id: "ORD-1",
  lines: [{ sku: "A", quantity: 1 }],
});

// Không thể gán lại order.id theo cách thông thường,
// nhưng mảng con và object phần tử không được freeze.
order.lines[0].quantity = 10;
~~~

Trong JavaScript strict mode, một số thao tác ghi lên object đã freeze có thể ném **TypeError**; ở các ngữ cảnh khác chúng có thể thất bại im lặng. Không nên dựa vào hình thức lỗi đó thay cho một hợp đồng domain có mã lỗi rõ ràng.

Thay vì cố deep-freeze mọi thứ, đôi khi giải pháp đơn giản là **không để tham chiếu mutable thoát ra khỏi lớp**; chỉ trả bản đọc, bản sao hoặc các phương thức truy vấn cụ thể. Chọn theo chi phí sao chép, dữ liệu lồng nhau và quyền sở hữu thật.

## 7. Trạng thái dùng chung và thao tác bất đồng bộ

**Bất biến ở trong bộ nhớ không đồng nghĩa thao tác cập nhật giữa nhiều tác nhân là nguyên tử.** Trong JavaScript, nhiều đoạn code đồng bộ không chạy song song trên một event loop thông thường, nhưng hai hàm **async** vẫn có thể xen kẽ tại các điểm **await**.

~~~ts
type InventoryRepository = {
  getAvailable(sku: string): Promise<number>;
  setAvailable(sku: string, available: number): Promise<void>;
};

async function reserveOneUnsafe(
  repository: InventoryRepository,
  sku: string
): Promise<boolean> {
  const available = await repository.getAvailable(sku);
  if (available < 1) return false;

  // Có thể có thao tác khác đọc cùng giá trị trước khi dòng này chạy.
  await repository.setAvailable(sku, available - 1);
  return true;
}
~~~

Nếu hai request cùng thấy **available = 1**, cả hai có thể trả **true** dù chỉ có một sản phẩm. Việc gói kết quả của **getAvailable()** trong một object bất biến **không giải quyết được race condition**: vấn đề nằm ở ranh giới đọc–kiểm tra–ghi và bảo đảm nguyên tử.

Một repository hỗ trợ cập nhật có điều kiện có thể cung cấp API:

~~~ts
interface ReservationStore {
  /**
   * Cố gắng trừ một đơn vị nếu số lượng còn ít nhất 1.
   * Hợp đồng yêu cầu kiểm tra và cập nhật cùng một thao tác nguyên tử
   * trong phạm vi kho dữ liệu thực tế.
   */
  tryReserveOne(sku: string): Promise<boolean>;
}

async function reserveOne(
  store: ReservationStore,
  sku: string
): Promise<boolean> {
  return store.tryReserveOne(sku);
}
~~~

Phần khó nằm ở **triển khai bảo đảm nguyên tử của tryReserveOne**, chẳng hạn một lệnh cập nhật có điều kiện trong database, transaction có isolation phù hợp hoặc compare-and-swap với cơ chế retry. Interface đơn thuần không tạo ra tính nguyên tử.

Đây là **sửa lỗi/thiết kế đồng thời**, có thể thay đổi hành vi khi có tranh chấp. Phải đặc tả và kiểm thử riêng; đừng gom lẫn với refactor private mutable state như mục 5.

### Một trạng thái theo request không nên sống trong singleton

~~~ts
class CheckoutCalculator {
  private currentCoupon = "NONE";

  setCoupon(code: string): void {
    this.currentCoupon = code;
  }

  calculate(priceVnd: number): number {
    return this.currentCoupon === "SAVE10"
      ? Math.round(priceVnd * 0.9)
      : priceVnd;
  }
}
~~~

Nếu instance này là singleton, request A đặt **SAVE10**, còn request B không đặt gì và gọi **calculate**, request B có thể nhận giá đã giảm dù không đủ điều kiện. Một thiết kế không chia sẻ coupon theo request có thể truyền coupon trực tiếp cho phép tính hoặc tạo đối tượng có vòng đời phù hợp. Trước khi đổi, phải xác minh các caller và hợp đồng đang được hỗ trợ.

## 8. Mutable Data liên hệ với các code smell khác thế nào?

| Code smell | Dấu hiệu liên quan tới mutation | Giả thuyết và lựa chọn cần kiểm chứng |
| --- | --- | --- |
| **Long Method** | Một phương thức dài cập nhật nhiều biến tạm hoặc object ở những bước xa nhau | Có thể dùng **Split Variable**, Extract Function và trả kết quả trung gian rõ ràng; giữ thứ tự side effect |
| **Large Class** | Một lớp sở hữu hàng loạt field mutable và nhiều lý do thay đổi | Xem nhóm bất biến và ownership; Extract Class nếu có trách nhiệm độc lập, không cắt đôi state phải nguyên tử |
| **Duplicate Code** | Cùng phép cập nhật hoặc validation bị sao chép ở nhiều nơi | Tập trung quy tắc vào một API nếu thật sự cùng hợp đồng; tránh gom hai policy độc lập |
| **Feature Envy** | Một service sửa trực tiếp các field của entity khác | Đưa hành vi về nơi sở hữu invariant bằng **Move Method** nếu hợp lý |
| **Shotgun Surgery** | Một thay đổi cấu trúc state phải sửa setter, mapper và callback ở nhiều tầng | Dùng encapsulation hoặc API ổn định khi nhiều caller đang truy cập trực tiếp |

Không có quan hệ một-một. Ví dụ **Large Class** không tự động có lỗi mutable state; một lớp lớn có thể giữ một aggregate với bất biến chung và việc chia nhỏ một cách máy móc còn nguy hiểm hơn.

## 9. Chọn refactoring theo nguyên nhân

| Kỹ thuật | Phù hợp khi | Điều cần bảo vệ |
| --- | --- | --- |
| **Encapsulate Variable/Collection** | Caller đang sửa trực tiếp field, array hoặc Map của thành phần khác | Getter không vô tình làm đổi identity, hiệu năng hoặc hợp đồng dữ liệu |
| **Change Reference to Value** | Cần truyền giá trị độc lập, không phải đối tượng chia sẻ để chỉnh sửa | Semantics của equality, identity, serialization và cách đồng bộ |
| **Replace Mutable Data with Immutable Data** | Nhiều đường ghi cùng một state; tạo phiên bản state mới giúp kiểm soát thay đổi | Đầu ra, lỗi, thứ tự, identity có thể quan sát và chi phí cấp phát |
| **Split Variable** | Một biến được tái sử dụng cho nhiều mục đích trong một Long Method | Thứ tự phép tính và miền giá trị |
| **Extract Function** | Một bước biến đổi dữ liệu có đầu vào/đầu ra rõ, có thể thuần hóa | Tác dụng phụ và thứ tự ngoại lệ |
| **Move Method** | Một thao tác sửa field ở lớp khác và xâm phạm bất biến | Ranh giới trách nhiệm, caller public và transaction |
| **Extract Class** | Các nhóm state có vòng đời, trách nhiệm và bất biến độc lập | Không tách đôi một invariant cần cập nhật cùng nhau |
| **Transaction / atomic update / lock** | Nhiều request/process có thể cùng đọc–kiểm tra–ghi | Tính nguyên tử, isolation, deadlock, retry, idempotency |

**Không thay thế giải pháp bảo vệ đồng thời bằng readonly**. Ngược lại, không cần transaction cho mọi thay đổi của một biến cục bộ thuần trong một hàm. Tầng bảo vệ phải tương xứng với nơi dữ liệu được chia sẻ.

## 10. Quy trình chẩn đoán và giảm rủi ro trước khi sửa

### Bước 1 — Mô tả sự cố hoặc khó khăn cụ thể

Ví dụ: “Mỗi khi sắp xếp danh sách hiển thị, thứ tự trong cache cũng đổi” hoặc “khi hai request cùng tạo đơn, đôi lúc reserved vượt onHand”. Một kết luận “code dùng quá nhiều let” chưa đủ mô tả vấn đề.

### Bước 2 — Tìm chủ sở hữu và tất cả đường đọc/ghi

Vẽ từ nơi tạo object đến các caller nhận tham chiếu, nơi sửa thuộc tính/mảng và nơi trạng thái được lưu. Đánh dấu object nào được dùng chung qua dependency injection, cache, event hoặc qua request.

### Bước 3 — Ghi bất biến và hợp đồng quan sát được

Xác định đầu vào hợp lệ, giá trị trả về, lỗi, identity/snapshot, thứ tự side effect, vòng đời và thao tác nào bắt buộc nguyên tử. Không tự coi mọi thay đổi từ trước đều là bug; xem đặc tả, consumer và dữ liệu lịch sử.

### Bước 4 — Lập giả thuyết có thể bác bỏ

Ví dụ: “Mảng được chia sẻ giữa hai tầng nên thao tác sort của tầng giao diện làm đổi cache”. Bằng chứng phản chứng sẽ là mỗi tầng đã nhận bản clone độc lập. Dùng test cố ý tạo alias và thay đổi một phía để xác định sự thật.

### Bước 5 — Thiết lập baseline từ test và quan sát

Test các chuỗi thao tác, trạng thái trung gian, lỗi không làm biến đổi state, bản snapshot cũ không đổi và tính nhất quán khi interleaving nếu có. Với hệ thống phân tán, test tích hợp ở boundary storage hoặc event mới là bằng chứng quan trọng.

### Bước 6 — Giới hạn quyền ghi bằng thay đổi nhỏ

Ưu tiên sửa một đường lộ tham chiếu hoặc một cụm cập nhật liên quan; tạo API cập nhật giữ invariant và trả bản đọc phù hợp. Nếu dùng copy-on-write, không vô tình thay đổi API public hay thay quy tắc nghiệp vụ đồng thời.

### Bước 7 — Đo và review tác động

Chạy type-check, unit/contract/integration test thích hợp, kiểm tra aliasing và hiệu năng khi có ngân sách. Tìm các caller ngoài repository hoặc code sử dụng identity/serialization nếu thay loại object.

### Bước 8 — Theo dõi sau triển khai

Quan sát lỗi bất biến, tranh chấp ghi, số lần retry/rollback, memory allocation và độ trễ của thao tác quan trọng. Không kết luận tuyệt đối từ một lần chạy xanh hoặc một khoảng thời gian không có lỗi.

Sơ đồ ngắn:

~~~text
Thấy mutation gây nghi ngờ
             |
             v
  Ai sở hữu? Ai cùng giữ alias?
             |
             v
  Bất biến và hợp đồng nào bị đe dọa?
             |
      +------+------+
      |             |
  Chưa đủ         Có bằng chứng
  bằng chứng          |
      |               v
  Quan sát/test   Chọn bảo vệ tối thiểu
                      |
                      v
               Refactor một bước
                      |
                      v
              Test + review + đo
~~~

## 11. Test và chỉ số: tránh kết luận từ cảm giác

### 11.1. Những loại test hữu ích

- **Contract tests:** xác nhận dữ liệu trả về, lỗi, snapshot và API còn như cũ sau refactoring.
- **Mutation/aliasing tests:** giữ tham chiếu cũ, thay một bản sao, kiểm tra object nguồn; dùng **Object.freeze** trong test khi phù hợp để phát hiện viết nhầm đầu vào.
- **Sequence tests:** chạy **reserve → restock → release** theo nhiều chuỗi, kiểm tra bất biến tại mỗi bước.
- **Property-based tests:** với các đầu vào hợp lệ, kiểm tra **0 ≤ reserved ≤ onHand** sau những chuỗi thao tác. Cần có generator và oracle đúng miền.
- **Interleaving tests:** điều khiển các điểm **await** để thử thứ tự xen kẽ dẫn tới tranh chấp; một test tuần tự không đủ.
- **Integration tests:** kiểm tra transaction, version column, cache hoặc event consumer nếu có trạng thái dùng chung ngoài process.

### 11.2. Chỉ số nên nhìn kèm ngữ cảnh

| Dữ liệu quan sát | Mục đích | Giới hạn |
| --- | --- | --- |
| Số nơi ghi vào một object | Xem ownership có phân tán không | Nhiều cập nhật nội bộ có thể vẫn hợp lệ |
| Số đường truyền alias ra khỏi component | Xem rủi ro sửa từ ngoài | Một alias có contract rõ chưa chắc là lỗi |
| Lỗi vi phạm bất biến | Kiểm tra rủi ro nghiệp vụ thực | Thiếu lỗi trong log không chứng minh an toàn |
| Số test phụ thuộc thứ tự | Nhận diện state chia sẻ hoặc cleanup yếu | Có thể có nguyên nhân từ môi trường test |
| Số lần contention/retry | Đo chi phí tranh chấp khi cập nhật nguyên tử | Retry là cơ chế hợp lệ nếu được thiết kế |
| Phân bổ bộ nhớ và p95 latency | Đánh giá chi phí copy-on-write | Thay đổi về tải và dữ liệu cũng ảnh hưởng |
| Số module phải sửa khi đổi invariant | Rủi ro Shotgun Surgery | Một thay đổi xuyên tầng hợp lệ vẫn có thể sửa nhiều nơi |

Việc giảm số **let**, **push** hoặc **setter** không phải mục tiêu cuối. Chất lượng tăng khi **quyền sở hữu rõ hơn, bất biến được bảo vệ tốt hơn và thay đổi ít gây ảnh hưởng ngoài dự kiến hơn**.

## 12. Những sai lầm thường gặp

**Cho rằng const đồng nghĩa immutable.** **const order = {...}** vẫn cho sửa property và array con. TypeScript **Readonly** cũng không tự bảo vệ runtime.

**Clone nông rồi cho rằng không còn alias.** Object con có thể vẫn là một tham chiếu dùng chung; cần hiểu cấu trúc dữ liệu và nhu cầu clone.

**Trả trực tiếp Map/Set nội bộ qua getter.** Caller có thể **set/delete/add**; nếu cần API chỉ đọc, TypeScript **ReadonlyMap** không bảo vệ runtime khỏi caller JavaScript hoặc cast bỏ kiểu.

**Freeze để “giải quyết concurrency”.** Object bất biến giúp hạn chế một kiểu lỗi cập nhật, nhưng không bảo đảm thao tác đọc–kiểm tra–ghi nguyên tử ở DB hoặc giữa nhiều request.

**Đổi sang immutable mà không xem xét identity.** Caller có thể dựa vào cùng tham chiếu cho cache, observer, framework hoặc cơ chế equality; thay toàn bộ object có thể đổi hành vi.

**Trộn bug fix với refactoring.** Khi phát hiện rò rỉ trạng thái giữa request hoặc race condition, sửa hành vi có thể là điều cần thiết nhưng phải được mô tả và test như một sửa lỗi riêng; không gọi đó là “chỉ thay let thành const”.

**Chia một aggregate cần bất biến chung thành nhiều service độc lập.** Việc này có thể khiến vấn đề khó kiểm soát hơn; cần xác định ranh giới transaction và quyền sở hữu state.

**Bọc tất cả state trong một GodState.** Dù chỉ còn một object mutable, nhiều module vẫn có thể sửa nó theo những lý do khác nhau. Encapsulation tốt đòi hỏi API và trách nhiệm rõ.

## 13. Tình huống luyện tập

### Tình huống A — Sắp xếp mảng làm đổi cache

Một repository lưu **orders: Order[]** và phương thức **getOrders()** trả thẳng mảng. Giao diện gọi **getOrders().sort(byCreatedAt)**. Sau đó, job xuất báo cáo thấy thứ tự trong cache thay đổi.

**Câu hỏi:** Cơ chế gây lỗi là gì, và hai cách giảm rủi ro phù hợp?

**Gợi ý:** Đây là aliasing: view và repository dùng cùng mảng. Có thể trả snapshot/bản sao ở boundary hoặc cung cấp API truy vấn/sắp xếp không sửa state nội bộ. Kiểm tra liệu caller hiện có phụ thuộc identity hay khả năng chỉnh sửa trực tiếp mảng không; nếu có, thay đổi là thay hợp đồng cần quản lý riêng.

### Tình huống B — Hai setter phá bất biến

Một **Account** có **creditLimitVnd** và **outstandingVnd**. Hai setter public có thể bị gọi độc lập, dẫn tới dư nợ vượt hạn mức theo chính sách hiện tại.

**Câu hỏi:** Có nên chuyển tất cả field sang **readonly** là đủ?

**Gợi ý:** Chưa. Cần có phương thức nghiệp vụ quản lý các thay đổi và bảo vệ bất biến, xác định trường hợp tăng hạn mức và ghi khoản nợ, hành vi lỗi và transaction. Readonly chỉ là một lớp bảo vệ khả năng gán, không thay cho chính sách nghiệp vụ.

### Tình huống C — Test chỉ lỗi khi chạy chung

Hai bài test của **CheckoutCalculator** chạy riêng đều xanh. Khi chạy đồng thời, test B đôi khi nhận mức giảm giá do test A đã đặt trên singleton.

**Câu hỏi:** Bằng chứng nào xác nhận nguyên nhân và hướng xử lý nào phù hợp?

**Gợi ý:** Kiểm tra scope của instance, trường mutable **currentCoupon**, thứ tự gọi và cách reset giữa test. Đưa dữ liệu theo request vào đối số của hàm hoặc đối tượng theo request có thể giảm rò rỉ. Nếu sửa API public, phải quản lý tương thích.

### Tình huống D — Freeze xong vẫn bị sửa

Nhóm dùng **Object.freeze({ items: [{ quantity: 1 }] })** rồi khẳng định toàn bộ giỏ hàng đã bất biến. Một callback vẫn tăng **items[0].quantity**.

**Câu hỏi:** Vì sao điều đó có thể xảy ra?

**Gợi ý:** **Object.freeze** là shallow với object thường; mảng và object con chưa bị freeze. Cần cân nhắc tránh lộ tham chiếu, sao chép đúng phạm vi hoặc thiết kế giá trị bất biến. Deep freeze cũng không tự xử lý I/O hay cập nhật đồng thời.

### Tình huống E — Hai request cùng giữ sản phẩm cuối

Kho còn một sản phẩm. Hai request chạy **getAvailable()**, đều nhận 1 rồi gọi **setAvailable(0)**, cả hai trả thành công.

**Câu hỏi:** Thay số lượng thành Value Object bất biến có giải quyết lỗi không?

**Gợi ý:** Không. Hai request thiếu thao tác nguyên tử giữa kiểm tra và ghi. Cần transaction/conditional update/compare-and-swap theo backend cùng test tranh chấp. Việc thay thiết kế đồng thời là thay đổi hành vi cần được thử nghiệm riêng.

### Tình huống F — Tối ưu bằng copy-on-write

Một aggregate chứa hàng chục nghìn phần tử. Sau refactor, mỗi cập nhật chỉ một phần tử lại clone toàn bộ mảng. Logic đúng nhưng p95 latency tăng mạnh.

**Câu hỏi:** Có phải immutable luôn tốt hơn?

**Gợi ý:** Không. Cần đo chi phí cấp phát, dữ liệu và mức tải thực, chọn cấu trúc dữ liệu phù hợp hoặc giới hạn vùng mutable có ownership rõ. Tối ưu độ bất biến không được làm vi phạm ngân sách hiệu năng đã cam kết.

## 14. Checklist trước khi xử lý Mutable Data

1. **Vấn đề cụ thể:** Có lỗi/rủi ro nào từ trạng thái thay đổi không dự đoán được hay chỉ đang thấy nhiều cú pháp gán?
2. **Ownership:** Ai tạo, ai giữ tham chiếu và ai được phép sửa state?
3. **Aliasing:** Getter, tham số, callback, cache hoặc event có làm rò rỉ object/mảng mutable không?
4. **Bất biến:** Những field nào phải luôn nhất quán? Đường ghi nào bảo vệ hoặc có thể phá quy tắc đó?
5. **Vòng đời:** State có sống qua nhiều request/test/job, nằm trong singleton hay được chia sẻ giữa process không?
6. **Đồng thời:** Có ranh giới **await**, transaction, lock hoặc cập nhật nguyên tử nào cần kiểm chứng không?
7. **Hợp đồng:** Getter, identity, snapshot, lỗi, thứ tự side effect và định dạng dữ liệu có được bảo toàn không?
8. **Phương án:** Encapsulate Collection, value update, Split Variable, Move Method hay atomic update giải quyết đúng nguyên nhân?
9. **Test:** Đã có test chuỗi thao tác, trạng thái trung gian, đường lỗi, alias và interleaving khi cần chưa?
10. **Chi phí:** Copy-on-write, clone hoặc lock có làm tăng memory/latency ở luồng nhạy cảm không?
11. **Ranh giới thay đổi:** Bug fix, điều chỉnh hợp đồng và refactoring thuần đã được tách rõ chưa?

## Ghi nhớ

- **Mutable Data trở thành code smell khi quyền sở hữu và tác động của thay đổi khó kiểm soát**, không phải cứ tồn tại biến mutable là thiết kế sai.
- **Aliasing, rò rỉ state, bất biến bị phân tán và phụ thuộc vào thứ tự thực thi** là những nguồn rủi ro cần tìm bằng chứng.
- **const, readonly, Object.freeze và clone bảo vệ các mức khác nhau**; không công cụ nào trong số đó tự giải quyết mọi vấn đề đồng thời hoặc API tương thích.
- **Giữ hợp đồng khi refactoring** bằng test đầu ra, lỗi, snapshot, identity và chuỗi thao tác; sửa bug về tranh chấp ghi phải có đặc tả và test riêng.
- **Chọn kỹ thuật theo ngữ cảnh, test và chỉ số**, ưu tiên quyền cập nhật có chủ sở hữu, bất biến được bảo vệ và mức đơn giản phù hợp hơn việc đổi toàn hệ thống sang một phong cách bất biến máy móc.
