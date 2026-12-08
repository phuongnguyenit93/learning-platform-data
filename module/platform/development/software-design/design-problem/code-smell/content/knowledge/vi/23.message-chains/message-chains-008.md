# Kiểm chứng lỗi giá trị rỗng và thay đổi cấu trúc đối tượng sau tái cấu trúc

Một biểu thức như **order.getCustomer().getProfile().getPrimaryContact().getEmail()** khiến người đọc phải biết nhiều tầng quan hệ mới lấy được một thông tin. Khi **Customer** đổi cách lưu **Profile**, hoặc **Profile** chuyển thông tin liên lạc sang một cấu trúc khác, caller ở nhiều nơi có thể phải sửa theo. Đó là dấu hiệu thường gặp của **Message Chains** (*chuỗi lời gọi*): một thành phần phụ thuộc sâu vào đồ thị đối tượng của thành phần khác thay vì nói rõ nó cần hành vi hoặc kết quả nào.

Một hướng cải thiện là **Hide Delegate** hoặc tạo truy vấn có ngữ nghĩa: thay vì lặp một chuỗi dài ở mọi nơi, caller yêu cầu **order.billingEmailOrNull()**. Nhưng refactoring này có hai vùng rủi ro:

- **Đường truy cập có thể gặp giá trị rỗng.** Trước đây gặp **null** ở tầng nào thì trả về **null**, ném lỗi, hay tiếp tục dùng giá trị mặc định? Nếu thay chuỗi bằng optional chaining hoặc Null Object mà không kiểm chứng, hành vi có thể đổi.
- **Cấu trúc đối tượng có thể là một phần của hợp đồng.** Caller có thể đang đọc **order.customer.profile...**, giữ tham chiếu tới object con, hoặc nhận JSON có các trường lồng nhau. Việc làm phẳng dữ liệu hoặc chuyển field sang nơi khác có thể phá caller dù phương thức mới tính ra đúng một email.

Bài thuộc chương **Chuỗi lời gọi**, trong module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu là nhận diện rủi ro trách nhiệm và bảo trì, xác minh bằng ngữ cảnh, test và bằng chứng, rồi chọn refactoring phù hợp thay vì sửa máy móc. Tư duy này còn liên quan đến **Long Method, Large Class, Duplicate Code, Feature Envy** và **Shotgun Surgery**.

## 1. Message Chains là gì và khi nào đáng lo?

Một message chain xuất hiện khi một đối tượng gọi phương thức để nhận một đối tượng khác, rồi tiếp tục gọi trên đối tượng đó, và cứ thế:

~~~ts
const email = order
  .getCustomer()
  .getProfile()
  .getPrimaryContact()
  .getEmail();
~~~

Đoạn mã trên giả định mọi tầng đều tồn tại. Nếu một method trả **null** tại runtime, lời gọi tầng tiếp theo có thể ném **TypeError**. Ngoài rủi ro lỗi rỗng, code còn cho thấy caller hiểu khá sâu về mối liên hệ giữa **Order**, **Customer**, **Profile** và **Contact**.

### Dấu hiệu đáng kiểm tra

- Nhiều lớp cùng viết chuỗi **getA().getB().getC()**, đặc biệt khi một tầng trung gian thường đổi.
- Một caller cần biết tên field, quan hệ và thứ tự của nhiều object chỉ để thực hiện một tác vụ đơn giản.
- Mọi lần đổi cấu trúc profile, address hoặc account đều kéo theo nhiều bản sửa ở UI, application service và test.
- Các nơi xử lý **null** khác nhau: chỗ ném lỗi, chỗ dùng **""**, chỗ dùng **null**, chỗ bỏ qua.
- Chuỗi gọi được lặp bên trong điều kiện hoặc vòng lặp, có thể gọi getter nhiều lần và quan sát trạng thái không nhất quán.
- Một lớp cung cấp rất nhiều getter để caller tự điều phối hành vi vốn có thể thuộc về nơi sở hữu dữ liệu.
- Việc thêm phương thức delegate để che chuỗi lại tạo **Middle Man** — một lớp có quá nhiều method chỉ chuyển tiếp.

### Không phải mọi chuỗi dấu chấm đều là code smell

~~~ts
const postalCode = orderView.shippingAddress.postalCode;
~~~

Nếu **orderView** là một read model bất biến được thiết kế để trình bày, caller có thể đọc các field công khai theo hợp đồng. Không nhất thiết phải thêm **orderView.postalCodeForShipping()** chỉ để giảm số dấu chấm.

Tương tự, cú pháp fluent **query.where(...).orderBy(...).limit(...)** có thể là một API có chủ đích: mỗi bước là một thao tác trên cùng khái niệm, không bắt người dùng hiểu đồ thị nội bộ. Hãy xem **lý do thay đổi, mức độ phụ thuộc và hợp đồng**, không tính số dấu chấm như một chỉ số tuyệt đối.

## 2. Hai vấn đề khác nhau: cấu trúc phụ thuộc và kết quả rỗng

Message Chains thường bị trộn với vấn đề **Null Pointer / Null Reference**, nhưng hai điều này không đồng nghĩa.

| Vấn đề | Câu hỏi trọng tâm | Ví dụ |
| --- | --- | --- |
| **Message Chains** | Caller có biết quá nhiều về cấu trúc object khác không? | Cần đi qua Customer → Profile → Contact để lấy email |
| **Null/undefined handling** | Khi một tầng vắng mặt, API hứa trả gì hoặc ném lỗi nào? | Không có Contact thì trả null; dữ liệu sai định dạng thì ném lỗi |
| **Data shape compatibility** | Tên trường, vị trí, sự có mặt và kiểu dữ liệu có là hợp đồng không? | JSON v1 có customer.profile.primaryContact |
| **Object identity / lifecycle** | Caller có phụ thuộc cùng một object, getter có tác dụng phụ không? | getProfile() trả cùng tham chiếu và có caching |
| **Inappropriate Intimacy** | Caller có điều khiển field hoặc bất biến của object khác không? | Sửa contact.email trực tiếp trong một aggregate |

Một chuỗi dài nhưng mọi tầng không thể null vẫn có thể tạo coupling mạnh. Một câu lệnh ngắn **order.email ?? ""** vẫn có thể sai hợp đồng nếu trước đây hệ thống phân biệt email rỗng và email không có.

**Mục tiêu của bài là kiểm chứng cả hai chiều:** giảm phụ thuộc vào cấu trúc **và** bảo vệ cách dữ liệu/lỗi được quan sát ở biên.

## 3. Đọc đúng ngữ nghĩa null, undefined và optional chaining

Trong TypeScript/JavaScript, cần phân biệt tối thiểu các trường hợp sau:

| Giá trị hoặc thao tác | Ý nghĩa | Rủi ro khi refactor |
| --- | --- | --- |
| **null** | Giá trị thiếu được biểu diễn chủ đích | Đổi thành undefined hoặc ném lỗi có thể phá caller |
| **undefined** | Không có giá trị, hoặc property chưa tồn tại | Khi serialize JSON, property có giá trị undefined thường bị bỏ |
| **""** | Chuỗi tồn tại nhưng rỗng | **||** coi là falsy; **??** giữ nguyên |
| **0** hoặc **false** | Giá trị hợp lệ nhưng falsy | Dùng **||** để mặc định có thể thay nghĩa |
| **a?.b** | Chỉ dừng nếu **a** nullish (null hoặc undefined) | Có thể đổi TypeError thành undefined |
| **x ?? fallback** | Chỉ dùng fallback khi x nullish | Không thay chuỗi rỗng, số 0 hoặc false |
| **x || fallback** | Dùng fallback với mọi giá trị falsy | Dễ nuốt dữ liệu rỗng hợp lệ |
| **x!** của TypeScript | Khẳng định non-null tại type-check | Không thêm kiểm tra runtime, không ngăn TypeError |

Ví dụ nhỏ:

~~~ts
const email: string | null = "";

const a = email ?? "missing";
const b = email || "missing";

console.log(a); // "" — giữ email là chuỗi rỗng.
console.log(b); // "missing" — đã đổi ngữ nghĩa.
~~~

Nếu API cũ trả **null** khi không có email, thay bằng **""** có thể khiến UI hiểu “địa chỉ đã được khai báo nhưng không hợp lệ” thay vì “chưa có địa chỉ”. Nếu API cũ ném lỗi khi profile không đúng cấu trúc, thêm **?.** có thể che lỗi dữ liệu và làm khó phát hiện hỏng schema.

### 3.1. Optional chaining không phải một cơ chế validation

~~~ts
const email = order.customer?.profile?.primaryContact?.email ?? null;
~~~

Biểu thức này trả **null** khi một mắt xích **null hoặc undefined**, nhưng nó không kiểm tra email có đúng kiểu **string** không, có rỗng không hay có hợp lệ theo chính sách liên lạc không. TypeScript không validate dữ liệu JSON ở runtime. Một chuỗi có vẻ “an toàn” có thể chỉ đang **biến dữ liệu sai thành fallback**, làm lỗi lộ diện muộn hơn.

### 3.2. Cẩn thận với method có thể không tồn tại

**customer?.getProfile()** chỉ bảo vệ trường hợp **customer** là nullish. Nếu **getProfile** không phải hàm, vẫn có thể ném **TypeError**. **customer?.getProfile?.()** còn bảo vệ việc method thiếu; thêm dấu **?.** thứ hai có thể làm thay hợp đồng bằng cách bỏ qua trường hợp object sai định dạng.

Không phải càng nhiều optional chaining thì code càng đúng. Cần biết hợp đồng nào cho phép **vắng mặt**, hợp đồng nào yêu cầu **phải có và báo lỗi nếu thiếu**.

## 4. Xây dựng ma trận hành vi trước khi đổi cấu trúc

Giả sử một API cần lấy email liên lạc chính từ Order. Dưới đây là ma trận **hợp đồng minh họa**:

| Đường dữ liệu | Kết quả mong đợi | Lý do |
| --- | --- | --- |
| Order không có Customer | **null** | Chưa gắn người mua |
| Có Customer nhưng chưa có Profile | **null** | Profile chưa được tạo |
| Có Profile nhưng chưa có PrimaryContact | **null** | Chưa khai báo liên lạc |
| Có Contact, email là **null** | **null** | Contact hiện chưa có địa chỉ |
| Có Contact, email là **""** | **""** | Giữ nguyên dữ liệu, không tự chuẩn hóa |
| Có Contact, email là chuỗi không rỗng | Chuỗi tương ứng | Trả đúng dữ liệu |
| Getter ném lỗi runtime | Truyền đúng lỗi đó | Không im lặng nuốt lỗi |
| Runtime truyền **undefined** ở nơi được đặc tả chỉ nhận **null** | Giữ cách báo lỗi hiện tại | Không tự hợp thức hóa dữ liệu ngoài hợp đồng |
| Một getter được gọi trong đường hợp lệ | Không tự gọi thêm nhiều lần | Getter có thể được override hoặc có tác dụng quan sát được |

Không phải mọi ứng dụng đều dùng ma trận này. Có ứng dụng yêu cầu **throw** nếu thiếu Profile, có ứng dụng dùng **Option/Result**, có ứng dụng cần fallback email của tổ chức. **Không tự chọn một chính sách mới trong khi refactor**; lấy chính sách thật từ API, test, dữ liệu lịch sử và người sở hữu nghiệp vụ.

### Hợp đồng cần ghi ngoài giá trị trả về

Ngoài **null/undefined/chuỗi**, hãy xác định **loại exception**, **thời điểm exception xảy ra**, **số lần gọi getter**, **object identity**, **khả năng sửa nested object**, **tên trường JSON**, **khả năng property bị bỏ khi serialize** và **các caller được hỗ trợ**. Đây là các chi tiết có thể quan sát dù kết quả của một ví dụ thông thường vẫn đúng.

## 5. Ví dụ chính: Hide Delegate nhưng giữ cách xử lý null

Ta sử dụng TypeScript, các lớp **Contact**, **Profile**, **Customer** và **Order**. Mỗi getter trả đúng dữ liệu đã được gán khi tạo; lớp không có I/O hoặc trạng thái mutable trong ví dụ. Các getter vẫn là API public được hỗ trợ.

### 5.1. Hợp đồng hiện có

1. **Order.getCustomer()** trả **Customer | null**. Tương tự, **Customer.getProfile()** và **Profile.getPrimaryContact()** trả object hoặc **null**.
2. **Contact.getEmail()** trả **string | null**; chuỗi rỗng **""** được giữ nguyên.
3. Hàm public **billingEmailOrNull(order)** trả **null** nếu một trong các tầng hợp lệ thiếu, hoặc trả đúng email ở tầng cuối.
4. Mỗi getter trên đường được đi qua được gọi **một lần**, theo thứ tự **getCustomer → getProfile → getPrimaryContact → getEmail**. Getter sâu hơn không được gọi nếu tầng trước trả **null**.
5. Nếu một getter ném lỗi, lỗi đó đi thẳng tới caller. Hàm không catch và không tự tạo fallback khi gặp exception.
6. Với dữ liệu runtime ngoài miền, chẳng hạn một getter trả **undefined** dù kiểu chỉ cho **null**, hành vi hiện tại không được âm thầm nới lỏng thành trả **null**.
7. Constructor, getter và hàm public được các caller khác dùng; không xóa hoặc đổi chữ ký trong bước refactoring.
8. Không có side effect nghiệp vụ, cache, serialization hoặc ORM trong các class minh họa. Ở hệ thống thật, phải xác minh những phần đó riêng.

### 5.2. Trước: hàm ngoài phải biết từng mắt xích

~~~ts
// order.ts — phiên bản trước
export class Contact {
  constructor(private readonly email: string | null) {}

  getEmail(): string | null {
    return this.email;
  }
}

export class Profile {
  constructor(private readonly primaryContact: Contact | null) {}

  getPrimaryContact(): Contact | null {
    return this.primaryContact;
  }
}

export class Customer {
  constructor(private readonly profile: Profile | null) {}

  getProfile(): Profile | null {
    return this.profile;
  }
}

export class Order {
  constructor(
    private readonly id: string,
    private readonly customer: Customer | null
  ) {}

  getId(): string {
    return this.id;
  }

  getCustomer(): Customer | null {
    return this.customer;
  }
}

export function billingEmailOrNull(order: Order): string | null {
  const customer = order.getCustomer();
  if (customer === null) return null;

  const profile = customer.getProfile();
  if (profile === null) return null;

  const contact = profile.getPrimaryContact();
  if (contact === null) return null;

  return contact.getEmail();
}
~~~

Đoạn này có ưu điểm: xử lý **null** từng tầng tường minh, gọi mỗi getter đúng một lần, không đánh giá mắt xích tiếp theo nếu mắt xích trước thiếu. Tuy nhiên, **billingEmailOrNull** ở ngoài Order vẫn hiểu chính xác đường **Customer → Profile → Contact**. Nếu cấu trúc nội bộ thay đổi, mỗi hàm tương tự ở UI, workflow hoặc báo cáo có thể phải sửa theo.

### 5.3. Sau: đưa yêu cầu có ngữ nghĩa về Order, giữ facade cũ

Phiên bản sau giữ nguyên **Contact**, **Profile**, **Customer** và chữ ký của tất cả constructor/getter ở trên. Riêng **Order** được bổ sung một method truy vấn có tên rõ, còn hàm public cũ chuyển tiếp. Để tiện đọc độc lập, dưới đây là **toàn bộ module thay thế**:

~~~ts
// order.ts — phiên bản sau
export class Contact {
  constructor(private readonly email: string | null) {}

  getEmail(): string | null {
    return this.email;
  }
}

export class Profile {
  constructor(private readonly primaryContact: Contact | null) {}

  getPrimaryContact(): Contact | null {
    return this.primaryContact;
  }
}

export class Customer {
  constructor(private readonly profile: Profile | null) {}

  getProfile(): Profile | null {
    return this.profile;
  }
}

export class Order {
  constructor(
    private readonly id: string,
    private readonly customer: Customer | null
  ) {}

  getId(): string {
    return this.id;
  }

  getCustomer(): Customer | null {
    return this.customer;
  }

  billingEmailOrNull(): string | null {
    const customer = this.getCustomer();
    if (customer === null) return null;

    const profile = customer.getProfile();
    if (profile === null) return null;

    const contact = profile.getPrimaryContact();
    if (contact === null) return null;

    return contact.getEmail();
  }
}

// Giữ hàm public để consumer cũ không phải đổi API.
export function billingEmailOrNull(order: Order): string | null {
  return order.billingEmailOrNull();
}
~~~

**Điểm được cải thiện:** các caller mới có thể gọi **order.billingEmailOrNull()** thay vì biết mọi object trung gian. Việc truy xuất đường liên lạc được đặt sau một API có ý nghĩa. Hàm public cũ vẫn tồn tại cho các caller chưa chuyển.

**Những điểm được giữ:** đường truy cập, thứ tự, số lần gọi getter, cách phân biệt **null** với **undefined**, lỗi runtime, giá trị **""**, constructor và getter công khai. Method mới gọi **this.getCustomer()** chứ không đọc thẳng field để tiếp tục tôn trọng semantics của getter, kể cả trong các tình huống lớp con override nó.

**Giới hạn:** đây là bước **giảm hiểu biết của caller**, chưa phải xóa hoàn toàn Message Chains khỏi codebase. Trong Order vẫn có chuỗi nội bộ để thực hiện truy vấn. Nếu Order trở thành nơi tập trung hàng trăm phương thức **getXFromYFromZ()**, nó có nguy cơ thành **Middle Man** hoặc **Large Class**. Cần cân nhắc ranh giới read model và chủ sở hữu truy vấn.

### 5.4. Hai lỗi refactoring tưởng như vô hại

**Lỗi thứ nhất: dùng fallback theo truthiness.**

~~~ts
// Không tương đương nếu email rỗng là giá trị cần giữ.
return contact.getEmail() || null;
~~~

Email **""** trước đây được trả là **""**; sau sửa trở thành **null**. Nếu muốn chuẩn hóa email rỗng, đó là thay đổi policy phải có yêu cầu/test riêng.

**Lỗi thứ hai: dùng optional chaining để nuốt dữ liệu sai.**

~~~ts
// Không mặc nhiên tương đương với các null-check bằng === null.
return this.getCustomer()
  ?.getProfile()
  ?.getPrimaryContact()
  ?.getEmail() ?? null;
~~~

Đoạn này ngắn, nhưng nếu một getter trả **undefined** trái với contract, optional chaining có thể trả **null** trong khi mã trước ném **TypeError** ở bước tiếp theo. **Có thể chọn đoạn này nếu hợp đồng thật sự coi null và undefined tương đương**, nhưng đó là quyết định dựa trên chứng cứ, không chỉ để giảm số dòng.

## 6. Kiểm thử trước/sau: rỗng ở từng tầng, lỗi và số lần truy cập

Bộ test Vitest sau có thể chạy cho **cả hai phiên bản thay thế nhau** vì chỉ dùng class và hàm public cũ. Nó kiểm tra hợp đồng đã ghi ở mục 5.1, không chỉ so sánh hai implementation với nhau.

~~~ts
import { describe, expect, it, vi } from "vitest";
import {
  Contact,
  Customer,
  Order,
  Profile,
  billingEmailOrNull,
} from "./order";

describe("billingEmailOrNull public contract", () => {
  it("trả null nếu Order không có Customer", () => {
    const order = new Order("ORD-1", null);

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("trả null nếu Customer không có Profile", () => {
    const order = new Order("ORD-2", new Customer(null));

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("trả null nếu Profile không có PrimaryContact", () => {
    const order = new Order(
      "ORD-3",
      new Customer(new Profile(null))
    );

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("giữ null khi Contact chưa có email", () => {
    const order = new Order(
      "ORD-4",
      new Customer(new Profile(new Contact(null)))
    );

    expect(billingEmailOrNull(order)).toBeNull();
  });

  it("không chuyển chuỗi email rỗng thành null", () => {
    const order = new Order(
      "ORD-5",
      new Customer(new Profile(new Contact("")))
    );

    expect(billingEmailOrNull(order)).toBe("");
  });

  it("trả đúng email và chỉ gọi từng getter một lần", () => {
    const contact = new Contact("billing@example.test");
    const profile = new Profile(contact);
    const customer = new Customer(profile);
    const order = new Order("ORD-6", customer);

    const customerSpy = vi.spyOn(order, "getCustomer");
    const profileSpy = vi.spyOn(customer, "getProfile");
    const contactSpy = vi.spyOn(profile, "getPrimaryContact");
    const emailSpy = vi.spyOn(contact, "getEmail");

    expect(billingEmailOrNull(order))
      .toBe("billing@example.test");
    expect(customerSpy).toHaveBeenCalledTimes(1);
    expect(profileSpy).toHaveBeenCalledTimes(1);
    expect(contactSpy).toHaveBeenCalledTimes(1);
    expect(emailSpy).toHaveBeenCalledTimes(1);
    expect(order.getCustomer()).toBe(customer);
  });

  it("giữ đường lỗi được ném bởi getter", () => {
    const customer = new Customer(null);
    vi.spyOn(customer, "getProfile").mockImplementation(() => {
      throw new Error("PROFILE_SOURCE_UNAVAILABLE");
    });
    const order = new Order("ORD-7", customer);

    expect(() => billingEmailOrNull(order))
      .toThrow("PROFILE_SOURCE_UNAVAILABLE");
  });

  it("không biến dữ liệu undefined ngoài hợp đồng thành null", () => {
    const invalidCustomer = undefined as unknown as Customer | null;
    const order = new Order("ORD-8", invalidCustomer);

    expect(() => billingEmailOrNull(order)).toThrow(TypeError);
  });
});
~~~

**Lưu ý về spy:** trong test ở trên, lời gọi **order.getCustomer()** sau kiểm tra số lần gọi là một lời gọi bổ sung **của test**, không phải của **billingEmailOrNull**. Nếu muốn đo tổng số lần gọi trên toàn bộ test, cần kiểm tra spy trước khi gọi getter trực tiếp hoặc reset bộ đếm. Ở đây assert **toHaveBeenCalledTimes(1)** nằm trước lời gọi cuối nên kiểm tra đúng hành vi của hàm cần test.

**Vì sao test undefined?** TypeScript type-check không đảm bảo dữ liệu runtime luôn đúng kiểu: JavaScript caller, dữ liệu legacy hoặc ép kiểu có thể đưa **undefined** vào. Test này *đặc tả hành vi quan sát được hiện có* cho đầu vào sai hợp đồng, không có nghĩa mọi API đều phải duy trì TypeError cho dữ liệu sai trong mọi phiên bản tương lai. Nếu nhóm quyết định chấp nhận undefined, thay đổi đó phải được ghi rõ và test riêng.

**Đây là ví dụ học thuật:** các test chưa được chạy trên repository của người học. Với code thật, phải mở rộng test theo constructor, framework, serialization, callback và consumer cụ thể.

## 7. Thay đổi cấu trúc object khác với giấu chuỗi gọi

Sau khi thay các caller nội bộ bằng **order.billingEmailOrNull()**, đội phát triển có thể muốn chuyển dữ liệu:

~~~text
Trước:
Order
  -> Customer
       -> Profile
            -> PrimaryContact
                 -> email

Sau, ở mô hình nội bộ:
Order
  -> BillingContactInfo
       -> email
~~~

**Hai thay đổi này cần tách về mặt quyết định:**

1. **Giấu chuỗi gọi**: bổ sung API có ý nghĩa và chuyển caller sang API đó, vẫn giữ các getter và object cũ. Đây có thể là refactoring bảo toàn hành vi theo phạm vi đã xác minh.
2. **Đổi đồ thị đối tượng**: di chuyển trường, xóa Profile, đổi Customer hoặc thay hình dạng JSON. Đây có thể làm hỏng caller công khai hoặc mất ý nghĩa của các trạng thái **null** khác nhau; cần bước migration/versioning hoặc adapter.

Nếu các getter **getCustomer/getProfile/getPrimaryContact** là public, việc chỉ bổ sung **billingEmailOrNull** **không** cho phép ta xóa chúng ngay. Một SDK, plugin, template, serializer hoặc UI có thể còn gọi trực tiếp đường cũ.

### 7.1. Tại sao chỉ giữ email cuối cùng có thể chưa đủ?

Hãy xét bốn object:

~~~json
{"customer":null}
{"customer":{"profile":null}}
{"customer":{"profile":{"primaryContact":null}}}
{"customer":{"profile":{"primaryContact":{"email":null}}}}
~~~

Nếu chỉ giữ kết quả **billingEmailOrNull() === null**, cả bốn trường hợp trở nên giống nhau. Tuy nhiên, caller có thể phân biệt:

- **Chưa có Customer**: đơn hàng khách vãng lai.
- **Có Customer nhưng chưa có Profile**: hồ sơ chưa hoàn tất.
- **Có Profile nhưng thiếu Contact**: chưa khai báo phương thức liên lạc.
- **Có Contact nhưng email null**: contact tồn tại nhưng chưa có địa chỉ.

Không được tự cho rằng ý nghĩa cụ thể trên là chính sách của mọi hệ thống; đây là **mô hình minh họa** cho nguy cơ làm mất thông tin khi làm phẳng cấu trúc.

Nếu consumer cần sự khác biệt này, một field **email: string | null** đơn lẻ **không đủ thông tin** để dựng lại JSON như cũ. Phải giữ mô hình trạng thái, có nguồn dữ liệu bổ sung hoặc thay đổi hợp đồng API có chủ đích.

## 8. Ví dụ thứ hai: đổi mô hình nội bộ nhưng giữ JSON v1

Giả sử một API hiện trả object **LegacyOrderV1**. Đội phát triển muốn lưu trạng thái liên lạc theo một union tường minh, thay vì phải truyền đồ thị object nullable qua các service nội bộ. Ta sẽ tạo **adapter đầu ra** để không phá cấu trúc JSON v1 khi triển khai nội bộ thay đổi.

### 8.1. Hợp đồng JSON cũ

~~~ts
type LegacyOrderV1 = Readonly<{
  orderId: string;
  customer: Readonly<{
    profile: Readonly<{
      primaryContact: Readonly<{
        email: string | null;
      }> | null;
    }> | null;
  }> | null;
}>;
~~~

API v1 **luôn có key** **orderId** và **customer**. Khi customer hiện hữu, key **profile** luôn có; khi profile hiện hữu, key **primaryContact** luôn có; khi contact hiện hữu, key **email** luôn có, kể cả khi giá trị là **null**. Đây là một phần **hợp đồng giả định** để dạy về tương thích.

### 8.2. Mô hình nội bộ mới giữ đủ phân biệt

~~~ts
type BillingPath =
  | Readonly<{ kind: "NO_CUSTOMER" }>
  | Readonly<{ kind: "NO_PROFILE" }>
  | Readonly<{ kind: "NO_CONTACT" }>
  | Readonly<{
      kind: "CONTACT";
      email: string | null;
    }>;

type NewOrderRecord = Readonly<{
  id: string;
  billingPath: BillingPath;
}>;
~~~

Đây là một **discriminated union**: nó có thể phân biệt bốn trạng thái từng được biểu diễn bằng vị trí **null** trên đường dữ liệu. Không cần dùng nhiều boolean như **hasCustomer/hasProfile/hasContact** có thể tạo ra tổ hợp bất hợp lệ.

Không phải hệ thống nào cũng cần union này. Nếu consumer chỉ cần email hoặc contract mới đã thay đổi, mô hình có thể đơn giản hơn. Ở đây union có **lý do cụ thể**: giữ thông tin để đáp ứng API v1.

### 8.3. Adapter khôi phục cấu trúc v1

~~~ts
function toLegacyOrderV1(record: NewOrderRecord): LegacyOrderV1 {
  switch (record.billingPath.kind) {
    case "NO_CUSTOMER":
      return {
        orderId: record.id,
        customer: null,
      };

    case "NO_PROFILE":
      return {
        orderId: record.id,
        customer: { profile: null },
      };

    case "NO_CONTACT":
      return {
        orderId: record.id,
        customer: {
          profile: { primaryContact: null },
        },
      };

    case "CONTACT":
      return {
        orderId: record.id,
        customer: {
          profile: {
            primaryContact: {
              email: record.billingPath.email,
            },
          },
        },
      };
  }
}
~~~

Hàm này tạo object v1 mới từ mô hình nội bộ, giữ **đúng tên key, vị trí key và các cấp null**. TypeScript có thể giúp kiểm tra exhaustiveness khi union mở rộng; ở dự án thực, cần cân nhắc dữ liệu JavaScript/JSON runtime sai định dạng và xử lý ở biên một cách có chủ đích.

### 8.4. Contract test cho vị trí null và hình dạng JSON

~~~ts
import { describe, expect, it } from "vitest";

describe("LegacyOrderV1 wire shape", () => {
  it("phân biệt thiếu Customer với thiếu Profile", () => {
    const noCustomer = toLegacyOrderV1({
      id: "ORD-1",
      billingPath: { kind: "NO_CUSTOMER" },
    });
    const noProfile = toLegacyOrderV1({
      id: "ORD-1",
      billingPath: { kind: "NO_PROFILE" },
    });

    expect(noCustomer).toStrictEqual({
      orderId: "ORD-1",
      customer: null,
    });
    expect(noProfile).toStrictEqual({
      orderId: "ORD-1",
      customer: { profile: null },
    });
    expect(JSON.stringify(noCustomer))
      .not.toBe(JSON.stringify(noProfile));
  });

  it("giữ PrimaryContact null ở đúng tầng", () => {
    const result = toLegacyOrderV1({
      id: "ORD-2",
      billingPath: { kind: "NO_CONTACT" },
    });

    expect(result).toStrictEqual({
      orderId: "ORD-2",
      customer: {
        profile: { primaryContact: null },
      },
    });
  });

  it("giữ key email ngay cả khi giá trị null", () => {
    const result = toLegacyOrderV1({
      id: "ORD-3",
      billingPath: { kind: "CONTACT", email: null },
    });

    expect(result).toStrictEqual({
      orderId: "ORD-3",
      customer: {
        profile: {
          primaryContact: { email: null },
        },
      },
    });
    expect(JSON.stringify(result))
      .toContain('"email":null');
  });

  it("giữ nguyên chuỗi email rỗng", () => {
    const result = toLegacyOrderV1({
      id: "ORD-4",
      billingPath: { kind: "CONTACT", email: "" },
    });

    expect(result.customer?.profile?.primaryContact?.email)
      .toBe("");
  });
});
~~~

Các test này thuộc **ví dụ thứ hai độc lập**; các kiểu và hàm adapter được đặt trong cùng scope/module khi chạy. Trong hệ thống thật, nên kiểm tra **HTTP response sau JSON serialization**, schema version, các code path trả lỗi và người tiêu thụ dữ liệu. Test một hàm tạo object chưa bảo đảm middleware hoặc serializer sẽ giữ nguyên body.

### 8.5. Nếu hình dạng v1 thực sự phải thay?

Khi muốn trả **{ orderId, billingEmail }** thay vì một object lồng nhau, đây là **đổi API**. Có thể giới thiệu endpoint/response **v2**, thông báo deprecation, hỗ trợ hai version trong giai đoạn chuyển tiếp và đo số consumer cũ còn hoạt động. Không nên lặng lẽ đổi schema trong một PR mang tên **“Remove Message Chains”**.

## 9. Property vắng mặt, undefined và null trên đường JSON

JavaScript phân biệt một property chưa tồn tại, property tồn tại với giá trị **undefined** và property tồn tại với giá trị **null**:

~~~ts
const missing = {};
const undefinedValue = { email: undefined };
const nullValue = { email: null };

console.log(Object.hasOwn(missing, "email"));        // false
console.log(Object.hasOwn(undefinedValue, "email")); // true
console.log(Object.hasOwn(nullValue, "email"));      // true

console.log(JSON.stringify(missing));        // "{}"
console.log(JSON.stringify(undefinedValue)); // "{}"
console.log(JSON.stringify(nullValue));      // '{"email":null}'
~~~

**Quan sát quan trọng:** đối với object thông thường, **JSON.stringify** thường bỏ property có giá trị undefined, nhưng giữ property có giá trị null. Vì vậy, một adapter trả **email: undefined** thay cho **email: null** có thể làm thay đổi **cấu trúc JSON**, không chỉ thay giá trị.

Hợp đồng còn có thể phân biệt:

- **Property bị bỏ**: không cung cấp thông tin hoặc yêu cầu áp dụng mặc định.
- **Property là null**: cố ý biểu diễn vắng mặt hoặc một thao tác xóa.
- **Property là ""**: đã cung cấp giá trị chuỗi rỗng.
- **Object trung gian là null**: một quan hệ hoặc trạng thái miền cụ thể chưa tồn tại.

Ý nghĩa này phụ thuộc API; không áp dụng máy móc quy tắc chung cho mọi dự án.

### 9.1. JSON không tự giữ identity và prototype

Serialization tạo **dữ liệu** chứ không giữ nguyên identity của các object JavaScript. Khi chuyển từ class instance sang JSON rồi parse, method/prototype và tham chiếu chung có thể biến mất. Nếu caller trong cùng process từng phụ thuộc **getProfile() === getProfile()** hoặc mutation trên object lồng nhau, chỉ so sánh JSON không đủ để khẳng định tương đương.

Ngược lại, nếu biên hợp đồng **chỉ** là JSON bất biến và caller không thấy class instance, test wire shape có thể quan trọng hơn identity nội bộ.

## 10. Getter có side effect, identity hoặc cơ chế lazy-load

Ví dụ ở mục 5 dùng getter thuần, nhưng code thật có thể khác:

~~~ts
class CustomerGateway {
  private profileReadCount = 0;

  getProfile(): Profile | null {
    this.profileReadCount += 1;
    return null;
  }

  reads(): number {
    return this.profileReadCount;
  }
}
~~~

Việc lặp **getProfile()** hai lần không chỉ dư phép tính; nó thay **reads()**. Trong hệ thống có lazy-load, getter còn có thể truy cập database, phát log hoặc trả object khác giữa các lần. Nếu refactoring đổi:

~~~ts
// Dễ gọi hai lần khi chỉ định điều kiện rồi lấy kết quả:
if (customer.getProfile() !== null) {
  use(customer.getProfile());
}
~~~

sang việc lưu một biến cục bộ có thể làm kết quả ổn định hơn, nhưng cũng có thể đổi số lần I/O nếu đó là hành vi đang được caller quan sát. Để làm refactoring thuần, phải xác định những gì thực sự thuộc hợp đồng.

### 10.1. Giữ cùng tham chiếu có thể là hợp đồng

~~~ts
const profileA = customer.getProfile();
const profileB = customer.getProfile();
console.log(profileA === profileB);
~~~

Nếu trước đây getter trả một object ổn định và caller dựa vào identity để caching, đăng ký observer hoặc cập nhật, đổi sang tạo DTO mới mỗi lần có thể phá hành vi. Ngược lại, với read model cố ý trả snapshot, tạo object mới có thể là thiết kế hợp lệ.

**Hide Delegate** bằng một hàm trả primitive thường làm giảm số caller cần biết identity nội bộ. Nhưng cho đến khi các getter cũ được ngừng hỗ trợ, không được tùy ý đổi semantics của chúng.

### 10.2. Tránh gọi getter không cần thiết

Khi tầng trước là null, không nên gọi tầng sau, kể cả để log hoặc xây một mặc định. Một bước refactor có thể làm lộ dữ liệu, khởi tạo tài nguyên hoặc ném lỗi ở đường trước đây không chạy.

Vì vậy test cần kiểm tra **đường dừng** và **số lần gọi**, không chỉ giá trị cuối trong trường hợp đầy đủ.

## 11. Null Object, Option và Result: không phải cách sửa tự động

Một mô hình có thể dùng **Null Object**:

~~~ts
interface ContactLike {
  emailOrNull(): string | null;
}

class MissingContact implements ContactLike {
  emailOrNull(): string | null {
    return null;
  }
}
~~~

Điều này đôi khi loại bỏ nhiều **if** trong code gọi. Tuy nhiên:

- Nếu **null** ở từng tầng biểu diễn trạng thái miền khác nhau, một Null Object duy nhất có thể làm mất thông tin.
- Nếu caller cũ yêu cầu **null** hoặc ném lỗi, trả một instance **MissingContact** làm đổi API hoặc identity.
- Nếu MissingContact dần chứa hàng loạt phương thức “không làm gì”, lớp có thể che lỗi dữ liệu thật.

Các kiểu **Option/Maybe** hoặc **Result/Either** có thể biểu diễn rõ *thiếu dữ liệu* so với *lỗi*, đặc biệt khi thiết kế API mới. Nhưng thay một hàm public trả **string | null** thành **Option<string>** là **đổi hợp đồng** đối với caller. Có thể cung cấp API mới và giữ wrapper cũ trong giai đoạn chuyển tiếp.

**Không kết luận công cụ nào tốt nhất chỉ bằng số null-check.** Chọn biểu diễn dựa trên ý nghĩa miền, môi trường ngôn ngữ và khả năng tương thích.

## 12. Chọn kỹ thuật: Hide Delegate, Extract Function hay thay boundary?

| Dấu hiệu đã xác minh | Kỹ thuật có thể phù hợp | Điều phải kiểm chứng |
| --- | --- | --- |
| Nhiều caller truy cập cùng một đường để lấy một giá trị nghiệp vụ | **Hide Delegate** hoặc query có tên rõ | Null, lỗi, gọi getter, API và hiệu ứng |
| Một method dài trộn truy xuất, kiểm tra và xử lý | **Extract Function** để đặt tên từng bước | Thứ tự đánh giá và side effect |
| Method gần như chỉ dùng dữ liệu/bất biến của object khác | **Move Method** nếu đúng owner | Không chuyển I/O hoặc chính sách ngoài vào entity sai chỗ |
| Caller chỉ cần một vài trường để hiển thị | **Read Model / DTO** chuyên biệt | JSON shape, mutability và version |
| Public SDK đã lộ đồ thị object | **Facade/compatibility adapter** theo giai đoạn | Không xóa getter/field cũ sớm |
| Nhiều liên hệ lồng nhau được dùng để sửa state | **Encapsulate Field/Collection**, hành vi domain | Quyền ghi và invariant |
| Cấu trúc nội bộ phải đổi nhưng wire schema cũ còn dùng | **Mapper/versioned adapter** | Vị trí null, key, serializer và trạng thái phân biệt |
| Hệ thống có API fluent có chủ đích | **Giữ nguyên** nếu dễ hiểu và hợp đồng rõ | Không tạo delegate cho mỗi thao tác |

### Cảnh báo về Middle Man

~~~ts
order.getCustomerName();
order.getCustomerAge();
order.getCustomerAddressCity();
order.getCustomerAddressStreet();
order.getCustomerProfileAvatar();
~~~

Nếu Order chỉ thêm hàng chục method chuyển tiếp cho mọi field của Customer, coupling có thể **chuyển từ chuỗi dấu chấm sang một API quá rộng**. Cân nhắc gom dữ liệu cho một use case thành read model hoặc đặt truy vấn ở application boundary đúng vai trò.

**Tạo một phương thức có ngữ nghĩa, không nhất thiết tạo một phương thức cho mỗi property.**

## 13. Quy trình refactor an toàn theo hai pha

### Pha A — Giảm hiểu biết của caller mà không đổi cấu trúc

1. **Tìm chuỗi đang bị lặp:** theo tên getter/field, call graph và các vị trí đọc/ghi.
2. **Ghi các trạng thái vắng mặt:** customer/profile/contact/email null; undefined ngoài hợp đồng; chuỗi rỗng; getter ném lỗi.
3. **Ghi bề mặt public:** class, constructor, getter, method, route, DTO và schema JSON.
4. **Tạo characterization/contract test:** kỳ vọng giá trị từng trạng thái, thứ tự và số lần getter, lỗi, các caller cũ.
5. **Bổ sung API có ngữ nghĩa:** chẳng hạn **order.billingEmailOrNull()**, đồng thời giữ API cũ.
6. **Chuyển từng caller nội bộ:** kiểm tra nơi nào cần email cuối, nơi nào thật sự cần Profile/Contact.
7. **Readback diff và chạy test trong dự án thật:** chỉ xác nhận hoàn thành khi dữ liệu và lỗi giữ đúng với hợp đồng.

### Pha B — Đổi mô hình nội bộ hoặc shape public có kiểm soát

1. **Làm rõ nhu cầu thay cấu trúc:** giảm coupling, đổi ownership hay phục vụ một chính sách dữ liệu mới?
2. **Phân loại dữ liệu được thấy:** object nội bộ, class API công khai, event, JSON response, database document, cache hoặc plugin interface.
3. **Kiểm tra mất thông tin:** flatten nhiều trạng thái null thành một null có làm mất khả năng dựng lại cấu trúc cũ không?
4. **Giữ adapter nếu cần:** bảo vệ wire shape, vị trí null, exception, object lifecycle và getter public.
5. **Tạo test cho cả hai phía:** mô hình nội bộ mới và hợp đồng v1 được serialize thực tế.
6. **Chuyển consumer theo lịch:** thống kê nơi còn dùng chuỗi getter và phiên bản API cũ.
7. **Gỡ bỏ có căn cứ:** chỉ ngừng hỗ trợ getter hoặc shape v1 khi versioning, migration và phạm vi consumer cho phép.

**Không nhất thiết thực hiện cả hai pha.** Nếu một truy vấn có ngữ nghĩa đã làm dependency đủ rõ và chi phí đổi cấu trúc lớn, giữ cấu trúc hiện có có thể là quyết định đúng.

## 14. Bằng chứng, công cụ và chỉ số để quyết định

Trong một dự án TypeScript, có thể dùng IDE **Find References**, call hierarchy, tìm kiếm cú pháp và lịch sử thay đổi để tìm các chuỗi lặp. Ví dụ lệnh **minh họa**, không phải kết quả đã chạy:

~~~bash
rg -n "getCustomer|getProfile|getPrimaryContact" src
rg -n "customer.*profile|primaryContact.*email" src
rg -n "\\?\\.|\\?\\?|\\|\\|" src
rg -n "JSON.stringify|toJSON|class-transformer" src
~~~

Tìm kiếm bằng ký tự chỉ tạo danh sách ứng viên: optional chaining có thể có nhiều mục đích khác, và chuỗi getter có thể được ẩn sau alias hoặc dynamic property access.

| Dữ liệu quan sát | Có thể dùng để đánh giá | Giới hạn |
| --- | --- | --- |
| Số caller biết Customer → Profile → Contact | Mức coupling với đồ thị object | Không phải mọi truy cập của read model đều xấu |
| Số commit sửa đồng thời các caller khi đổi Profile | Dấu hiệu **Shotgun Surgery** | Một thay đổi xuyên tầng hợp lệ vẫn có thể sửa nhiều file |
| Số chính sách null/fallback khác nhau | Nguy cơ inconsistency | Một số khác biệt là yêu cầu đúng của từng use case |
| Lỗi TypeError ở các đường truy cập | Tín hiệu thiếu kiểm soát đầu vào hoặc schema | Stack trace cần phân tích, không suy mọi lỗi do Message Chains |
| Số lần gọi getter/lazy-load | Có thể ảnh hưởng I/O và hiệu năng | Getter thuần trong ví dụ không đồng nghĩa mọi getter đều thuần |
| Tần suất dùng API v1 | Bằng chứng hỗ trợ kế hoạch migration | Consumer offline hoặc job hiếm có thể không xuất hiện trong cửa sổ ngắn |
| Mức coverage cho case null và invalid runtime | Chỉ ra các trường hợp test còn thiếu | Coverage không tự chứng minh contract đúng |
| Thời gian sửa một thay đổi tương đương | Chi phí bảo trì thực tế | Cần so với yêu cầu và quy mô tương đương |

Hãy dùng chỉ số cùng **ngữ cảnh và bằng chứng hành vi**. Mục tiêu không phải đưa số dấu chấm về 0 mà là giảm rủi ro khi đồ thị thay đổi.

## 15. Liên hệ với các code smell khác

| Code smell | Có thể liên quan đến Message Chains như thế nào? | Điều không nên làm máy móc |
| --- | --- | --- |
| **Long Method** | Hàm dài liên tục lần theo object graph và lặp null-check | Chỉ bọc cả chuỗi trong một lambda/hàm dài khác |
| **Large Class** | Một lớp có quá nhiều method delegate để giấu đường truy cập | Tạo hàng trăm getter chuyển tiếp, biến thành Middle Man |
| **Duplicate Code** | Cùng chuỗi getter và fallback bị sao chép nhiều nơi | Gom những fallback khác nhau về cùng một mặc định |
| **Feature Envy** | Method ngoài chủ yếu đọc field của Profile/Customer để quyết định quy tắc của họ | Move Method vào Order nếu quy tắc thật sự thuộc Profile hoặc adapter |
| **Shotgun Surgery** | Đổi vị trí field trong Profile kéo theo hàng loạt sửa ở caller | Đổi shape public mà không có adapter/contract test |

Message Chains và **Inappropriate Intimacy** cũng có thể chồng nhau. Một chuỗi **getA().getB().setC(...)** không chỉ đọc sâu mà còn điều khiển state của thành phần khác. Khi đó cần xem cả **ownership, invariant và quyền ghi**, không chỉ thêm một method trả giá trị.

## 16. Những sai lầm thường gặp

**Thay tất cả null-check bằng optional chaining.** Code ngắn hơn nhưng có thể đổi **TypeError** thành null hoặc undefined, che dữ liệu sai hợp đồng.

**Dùng || để chọn giá trị mặc định.** **""**, **0** hoặc **false** hợp lệ có thể bị thay bằng fallback. Cần phân biệt truthiness với nullish.

**Dùng non-null assertion để “sửa” lỗi.** **x!** chỉ là chỉ thị type-check; runtime vẫn có thể gặp null và ném lỗi.

**Xóa getter public ngay sau khi thêm Hide Delegate.** Consumer bên ngoài có thể cần quyền đọc Profile hoặc dựa vào identity của object cũ. Giữ API cũ hoặc quản lý version.

**Đổi tất cả object lồng nhau thành một property phẳng.** Có thể làm mất trạng thái miền riêng biệt hoặc key của JSON v1. Nếu dữ liệu không đủ để dựng lại shape cũ, phải đổi hợp đồng có chủ đích.

**Thêm một Null Object ở mọi tầng.** Có thể tạo nhiều object không có ý nghĩa và làm mất phân biệt giữa thiếu Customer, thiếu Profile và Contact không có email.

**Dùng try/catch để nuốt mọi lỗi rồi trả null.** Lỗi schema, I/O, authorization hoặc bug getter có thể bị che và không được báo đúng.

**Tạo Middle Man.** Một lớp chứa quá nhiều phương thức chuyển tiếp cho từng trường có thể khó bảo trì hơn read model phù hợp.

**Chỉ test happy path.** Email đầy đủ không kiểm tra null ở từng tầng, chuỗi rỗng, lỗi getter, JSON null/undefined hoặc compatibility của caller.

**Lầm tưởng compiler bảo vệ mọi dữ liệu runtime.** TypeScript có thể mô tả **Customer | null**, nhưng JSON, JavaScript caller hoặc library có thể đưa **undefined** hoặc object sai kiểu.

**Đổi thứ tự getter có side effect.** Một getter có lazy-load hoặc bị override có thể tạo lỗi khác nếu gọi thêm hoặc đổi thứ tự.

**Cho rằng mọi DTO lồng nhau là smell.** Với read-only API được công bố, việc đọc nested property có thể chính là cách truy cập đúng; sửa chỉ vì số dấu chấm có thể làm phức tạp hóa thiết kế.

## 17. Tình huống luyện tập

### Tình huống A — Thiếu Profile nhưng hệ thống phải báo lỗi

Code cũ:

~~~ts
return order.getCustomer().getProfile().getEmail();
~~~

Đội phát triển đổi thành:

~~~ts
return order.getCustomer()?.getProfile()?.getEmail() ?? null;
~~~

**Câu hỏi:** Có chắc đã bảo toàn hành vi không?

**Gợi ý:** Không. Nếu hợp đồng cũ yêu cầu Customer và Profile tồn tại, null từng tầng trước đây có thể ném lỗi. Code mới tự trả null, làm thay đổi cách phát hiện dữ liệu sai. Cần xác minh đặc tả, test trường hợp thiếu và quyết định có chủ đích việc đổi lỗi thành fallback.

### Tình huống B — Email có giá trị ""

Một API cũ phân biệt email chưa có (**null**) với email có mặt nhưng rỗng (**""**). Khi refactor, người viết thêm **|| null** để “đơn giản hóa”.

**Câu hỏi:** Kỳ vọng nào phải được test?

**Gợi ý:** **""** phải được giữ **""** nếu đó là hợp đồng cũ. **||** không phù hợp khi chuỗi rỗng có ý nghĩa; có thể cần **??** hoặc nhánh rõ theo đặc tả.

### Tình huống C — Đổi tên trường JSON dù kết quả email không đổi

API v1 trả **customer.profile.primaryContact.email**. Sau khi thêm **billingEmailOrNull**, đội phát triển trả **billingEmail** ở cấp Order và bỏ toàn bộ các object lồng nhau.

**Câu hỏi:** Vì sao test của **billingEmailOrNull** xanh vẫn chưa đủ?

**Gợi ý:** Caller có thể đang parse JSON theo schema v1 hoặc phân biệt các vị trí null của các object trung gian. Cần contract test response thực, điều tra consumer, giữ adapter v1 hoặc công bố API v2 và migration.

### Tình huống D — Getter không thuần

**getProfile()** tạo một đối tượng qua lazy-load và ghi metric mỗi khi gọi. Bản refactor gọi method này trong điều kiện, rồi gọi lại để lấy dữ liệu.

**Câu hỏi:** Những điều gì đã đổi?

**Gợi ý:** Số lần gọi, khả năng có I/O/exception, thời điểm load và identity có thể khác. Lưu kết quả vào biến cục bộ và test số lần gọi nếu muốn giữ semantics cũ. Khi đổi chiến lược cache, xem đó là thay đổi hành vi riêng.

### Tình huống E — Cần dữ liệu trung gian chứ không chỉ email

Một controller dùng **order.getCustomer().getProfile()** để hiển thị avatar, tên và trạng thái hoàn thiện hồ sơ. Reviewer yêu cầu mọi nơi chỉ dùng **order.billingEmailOrNull()**.

**Câu hỏi:** Yêu cầu này có hợp lý không?

**Gợi ý:** Không, vì controller cần dữ liệu khác. Một read model/DTO dành cho UI có thể đúng hơn. Hide Delegate cho email nên chỉ dùng ở những nơi thật sự cần email; không ép mọi consumer vào một truy vấn không đủ thông tin.

### Tình huống F — Thay class bằng snapshot mới

Trước đây **getProfile()** luôn trả đúng một instance Profile. Sau refactoring, getter tạo object mới mỗi lần, dù các property bằng nhau.

**Câu hỏi:** Khi nào thay đổi này có thể phá hợp đồng?

**Gợi ý:** Caller có thể dùng identity cho cache, map key, observer hoặc mutation có chủ đích. Cần xác minh public contract, test **toBe** khi identity được cam kết, hoặc tách API snapshot mới thay vì lặng lẽ đổi getter cũ.

### Tình huống G — Flatten làm mất thông tin

Mô hình cũ phân biệt **customer = null**, **profile = null**, **contact = null** và **email = null**. Mô hình mới chỉ lưu **email: string | null**.

**Câu hỏi:** Có thể khôi phục chính xác JSON v1 trong mọi trường hợp không?

**Gợi ý:** Không thể chỉ từ **email:null** nếu không lưu thêm trạng thái phân biệt hoặc có nguồn dữ liệu khác. Cần union/discriminator hoặc chấp nhận thay hợp đồng API có quản lý.

### Tình huống H — Đưa mọi query lên Order

Sau khi sửa một message chain, Order có thêm 80 method chuyển tiếp như **customerAddressCity**, **customerProfileAvatar**, **customerMembershipLevel**.

**Câu hỏi:** Smell nào có thể xuất hiện, và lựa chọn khác là gì?

**Gợi ý:** Middle Man/Large Class và phụ thuộc rộng. Hãy xem use case, ownership và khả năng tạo read model/DTO có nghĩa, hoặc để consumer đọc một API dữ liệu ổn định khi đó là hợp đồng phù hợp.

## 18. Checklist trước khi sửa Message Chains

1. **Dấu hiệu:** Chuỗi gọi có làm consumer phụ thuộc sâu vào cấu trúc, hay là API fluent/read model có chủ đích?
2. **Nhu cầu:** Caller thật sự cần giá trị cuối, một hành vi nghiệp vụ hay nhiều dữ liệu trung gian?
3. **Đường rỗng:** Tầng nào có thể **null/undefined**? Mỗi trường hợp trả, bỏ qua hay ném lỗi?
4. **Giá trị biên:** Chuỗi rỗng, số 0 và false có phải dữ liệu hợp lệ cần giữ không?
5. **Hành vi getter:** Thứ tự, số lần gọi, lazy-load, override và exception có là hợp đồng không?
6. **Ownership:** Truy vấn/hành vi thuộc Order, Profile, read model, adapter hay application service?
7. **Cấu trúc:** Những getter, field, class hoặc schema nào đang được caller public sử dụng?
8. **Identity:** Caller có dựa vào tham chiếu của nested object, tính mutable hoặc snapshot không?
9. **Wire shape:** Property vắng mặt, undefined, null và object trung gian có được giữ qua JSON serialization không?
10. **Chọn kỹ thuật:** Hide Delegate, Extract Function, Move Method, adapter phiên bản hay giữ cấu trúc hiện tại phù hợp nhất?
11. **Tương thích:** Có cần giữ getter cũ, facade, version v1, migration hoặc deprecation không?
12. **Test:** Có trường hợp null từng tầng, email rỗng, getter ném lỗi, số lần gọi và contract JSON không?
13. **Bằng chứng:** Đã kiểm tra consumer ngoài repository, lịch sử đổi cấu trúc và lỗi thực tế chưa?
14. **Đánh đổi:** Giải pháp có giảm coupling hay chỉ tạo một Middle Man với nhiều phương thức chuyển tiếp?
15. **Phân loại thay đổi:** Nếu sửa schema hoặc policy null, đã tách khỏi refactoring bảo toàn hành vi chưa?

## Ghi nhớ

- **Message Chains là tín hiệu caller có thể phụ thuộc quá sâu vào đồ thị đối tượng**, không phải quy tắc cấm mọi chuỗi dấu chấm hoặc read model lồng nhau.
- **Khi Hide Delegate hoặc trích xuất truy vấn, kiểm chứng null tại từng mắt xích**, phân biệt **null**, **undefined**, **""**, exception và số lần gọi getter.
- **Đổi cấu trúc object có thể phá hợp đồng dù giá trị cuối vẫn đúng**: getter public, identity, vị trí null và JSON schema đều cần được xem xét.
- **Tách refactoring giảm coupling khỏi migration thay shape**; giữ facade hoặc adapter v1 khi còn consumer, và kiểm tra wire contract thực tế.
- **Dựa vào ngữ cảnh, test, chủ sở hữu dữ liệu và bằng chứng thay đổi**, không dùng optional chaining, Null Object hoặc hàng loạt method delegate một cách máy móc.
