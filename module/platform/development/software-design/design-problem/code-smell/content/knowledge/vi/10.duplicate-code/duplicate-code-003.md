# Phát hiện biến thể gần giống và điều kiện bị sao chép ở nhiều nơi

**Duplicate Code** không chỉ là hai khối mã giống nhau từng ký tự. Trong hệ thống thực tế, một quy tắc thường được sao chép rồi chỉnh đôi chút: đổi tên biến, đảo thứ tự câu lệnh, thêm một nhánh ngoại lệ, thay ngưỡng **>=** thành **>** hoặc kiểm tra cùng điều kiện theo cách diễn đạt khác. Những biến thể này khó nhận ra hơn một đoạn copy/paste nguyên vẹn; chúng có thể khiến một thay đổi nghiệp vụ được cập nhật ở nơi này nhưng bị quên ở nơi khác.

Chương **Mã trùng lặp** thuộc module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL** hướng đến việc nhận diện dấu hiệu làm giảm khả năng bảo trì, kiểm chứng bằng ngữ cảnh, test và chỉ số, rồi chọn refactoring phù hợp. Bài này tập trung vào **phát hiện đoạn mã gần giống (near-duplicate)** và **điều kiện bị sao chép ở nhiều vị trí**. Trọng tâm không phải xóa được bao nhiêu dòng: trước tiên phải xác minh các đoạn mã có **cùng một quy tắc** hay chỉ giống nhau về hình thức.

## 1. Vì sao phát hiện mã trùng lặp khó hơn tìm đoạn giống hệt?

Ví dụ hai nơi cùng xét quyền miễn phí vận chuyển:

~~~ts
// Tại màn hình xem trước:
subtotalVnd >= 500_000 &&
zone === "CITY" &&
!hasHazardousItem;

// Tại bước chốt đơn:
subtotalVnd > 500_000 &&
zone === "CITY" &&
!hasHazardousItem;
~~~

Hai biểu thức gần như giống nhau, nhưng **không tương đương tại đúng ngưỡng 500.000 đồng**. Nếu yêu cầu nghiệp vụ nói miễn phí từ 500.000 đồng trở lên, bước chốt đơn đang có lỗi; nếu có hai chính sách khác nhau cho xem trước và chốt đơn, việc giống nhau chỉ là một phần biểu thức. Không thể tự chọn một cách sửa trước khi biết hợp đồng.

Một đoạn mã có thể trở thành biến thể gần giống qua các thao tác:

- Đổi tên biến, định dạng, comment hoặc cách đặt ngoặc.
- Thay hằng số, toán tử so sánh hoặc thứ tự các nhánh điều kiện.
- Thêm nhánh xử lý lỗi, log, audit hay ngoại lệ cho một luồng.
- Thay câu lệnh **if** bằng **ternary**, **switch**, toán tử logic hoặc một hàm helper.
- Đảo thứ tự điều kiện có cùng kết quả logic trong trường hợp thuần, nhưng có thể khác thứ tự đánh giá và tác dụng phụ.
- Chuyển logic sang một ngôn ngữ, tầng kiến trúc hoặc dịch vụ khác.

Vì vậy, **tìm chuỗi giống nhau là bước sàng lọc, không phải bằng chứng về cùng một trách nhiệm**. Ngược lại, hai đoạn mã khác cú pháp vẫn có thể biểu diễn đúng một quy tắc nghiệp vụ bị lặp.

## 2. Các mức độ tương đồng và giới hạn của từng cách phát hiện

Trong nghiên cứu và công cụ phân tích clone, người ta thường phân biệt các mức sau:

| Nhóm tương đồng | Đặc điểm | Ví dụ | Gợi ý phát hiện |
| --- | --- | --- | --- |
| **Type 1: giống gần như nguyên văn** | Chỉ khác khoảng trắng, xuống dòng hoặc comment | Hai hàm có cùng lệnh với định dạng khác | So khớp text sau chuẩn hóa định dạng |
| **Type 2: khác tên hoặc literal** | Cùng cấu trúc, nhưng đổi identifier, kiểu hoặc hằng số nhất định | **calculateRetailTax(amount)** và **calculateWholesaleTax(total)** có thân tương tự | Token hóa và chuẩn hóa identifier/literal có kiểm soát |
| **Type 3: giống nhưng có chèn, xóa hoặc sửa lệnh** | Một bản được phát triển từ bản kia, có thêm nhánh hoặc câu lệnh | Một luồng thêm điều kiện **isPriority** hoặc log | So khớp chuỗi token/AST có dung sai, đọc diff |
| **Type 4: tương đồng về ý nghĩa** | Cùng phép tính hoặc hành vi, dù cấu trúc có thể khác nhiều | Một nơi dùng vòng lặp, nơi khác dùng **filter()** | Hiểu miền nghiệp vụ, kiểm thử hành vi, phân tích luồng dữ liệu |

Tên và ranh giới các loại clone có thể khác giữa công cụ hoặc tài liệu. Phân loại giúp chọn cách tìm, nhưng **không cho biết đoạn mã có nên hợp nhất hay không**.

Đặc biệt, **tương đồng về kết quả trên vài dữ liệu không chứng minh tương đương toàn bộ hành vi**. Hai hàm có thể trả cùng giá trị nhưng khác lỗi, thứ tự tác dụng phụ, transaction hoặc xử lý đầu vào biên.

### 2.1. Tương đồng cú pháp không nhất thiết là trùng nghiệp vụ

~~~ts
function retailFee(totalVnd: number): number {
  return totalVnd >= 500_000 ? 0 : 30_000;
}

function wholesaleFee(totalVnd: number): number {
  return totalVnd >= 500_000 ? 0 : 30_000;
}
~~~

Hai hàm hiện giống hệt, nhưng nếu **bán lẻ** được điều chỉnh theo chương trình khuyến mãi còn **bán sỉ** theo hợp đồng đại lý, chính sách có thể tiến hóa độc lập. Gom ngay thành một hàm dùng chung sẽ tạo coupling giữa hai quy tắc vốn có quyền thay đổi khác nhau.

Câu hỏi cần xác minh là: **chúng cùng nguồn đặc tả, cùng chủ sở hữu và cùng lý do thay đổi hay chỉ tình cờ có cùng giá trị hôm nay?**

### 2.2. Cú pháp khác nhau vẫn có thể lặp một quy tắc

~~~ts
// Cách diễn đạt A:
const eligibleByConjunction = verified && !blocked;

// Cách diễn đạt B:
const eligibleByNegation = !(blocked || !verified);
~~~

Với **verified** và **blocked** là giá trị boolean thuần đã được lấy sẵn, hai biểu thức trên tương đương về giá trị theo định luật De Morgan. Chúng có thể cùng cài đặt một quy tắc quyền truy cập. Nhưng nếu điều kiện thực tế là các lời gọi hàm có tác dụng phụ hoặc getter có thể ném lỗi, việc tự do đảo thứ tự đánh giá không còn hiển nhiên an toàn.

## 3. Điều kiện bị sao chép: điểm dễ phát sinh khác biệt âm thầm

**Duplicated Conditional** thường xuất hiện khi một quyết định nghiệp vụ được diễn đạt lại tại nhiều tầng:

~~~text
Controller: có được thao tác không?
     |
Service: có được áp dụng chính sách không?
     |
Batch job: có được xử lý theo chính sách đó không?
     |
Event consumer: có thỏa điều kiện chuyển trạng thái không?
~~~

Không phải mọi lần kiểm tra cùng tên đều thừa. **Kiểm tra dữ liệu ở API boundary** và **bảo vệ bất biến ở domain** có thể cùng tồn tại vì phục vụ hai mục đích khác nhau. Vấn đề cần điều tra là **cùng một quyết định nghiệp vụ bị viết lại không nhất quán**, làm thay đổi một ngưỡng hoặc một ngoại lệ phải sửa ở nhiều nơi.

### 3.1. Những khác biệt nhỏ cần soi kỹ

| Hai biến thể | Khác biệt thực tế | Câu hỏi phải đặt ra |
| --- | --- | --- |
| **amount >= limit** / **amount > limit** | Khác tại đúng ngưỡng | Ngưỡng bao gồm hay loại trừ? |
| **a && b** / **a \|\| b** | Khác rất nhiều tổ hợp đầu vào | Hai điều kiện bắt buộc đồng thời hay chỉ cần một? |
| **!isBlocked** / **isActive** | Không chắc phủ định của nhau | Có trạng thái pending, suspended hoặc chưa xác thực không? |
| **status === "PAID"** / **status !== "UNPAID"** | Khác nếu có nhiều trạng thái | Miền trạng thái có những giá trị nào? |
| **price \|\| defaultPrice** / **price ?? defaultPrice** | **0** bị thay thế với **\|\|**, được giữ với **??** | Giá trị 0 có hợp lệ và có ý nghĩa không? |
| **items.length > 0** / **items != null** | Một bên kiểm tra rỗng, một bên chỉ kiểm tra tồn tại | Đầu vào null, rỗng có cùng ý nghĩa không? |
| **if (a) if (b)** / **if (a && b)** | Có thể cho kết quả giống với giá trị thuần | Có nhánh **else**, getter, side effect hay exception không? |

Trong JavaScript/TypeScript, **&&** và **\|\|** có cơ chế short-circuit; biểu thức bên phải có thể không được đánh giá. Vì vậy, khi hợp nhất điều kiện, phải kiểm tra cả **thứ tự gọi hàm**, **lỗi** và **tác dụng phụ** nếu chúng là một phần của hành vi mà caller phụ thuộc.

### 3.2. Lập bảng quyết định trước khi khẳng định hai điều kiện tương đương

Giả sử một chính sách miễn phí vận chuyển có ba yếu tố:

- **subtotalVnd >= 500_000**;
- **zone === "CITY"**;
- **hasHazardousItem === false**.

Bảng quyết định giúp so sánh hai biến thể:

| Tổng đơn | Khu vực | Có hàng nguy hiểm | Miễn phí theo đặc tả giả định? |
| ---: | --- | --- | --- |
| 499.999 | CITY | Không | Không |
| 500.000 | CITY | Không | **Có** |
| 500.001 | CITY | Không | Có |
| 700.000 | REMOTE | Không | Không |
| 700.000 | CITY | Có | Không |
| 700.000 | REMOTE | Có | Không |

Ở trường hợp **500.000 / CITY / không có hàng nguy hiểm**, điều kiện **>=** cho **true**, điều kiện **>** cho **false**. Một test chỉ dùng tổng đơn 700.000 không thể phát hiện sai khác này.

Với nhiều điều kiện boolean, có thể lập **truth table** hoặc dùng test theo từng ranh giới và tương tác quan trọng. Không phải lúc nào cần thử toàn bộ mọi tổ hợp, nhưng phải bảo vệ những nhánh có khả năng phát sinh sai sót và có ý nghĩa nghiệp vụ.

## 4. Ví dụ xuyên suốt: biến thể điều kiện ở màn hình xem trước và chốt đơn

Giả sử hệ thống có hai hàm ở hai vị trí khác nhau: tính phí vận chuyển khi người dùng **xem trước đơn**, và tính lại phí khi **chốt đơn**. Cả hai đang dựa vào chính sách miễn phí cho đơn từ 500.000 VND, tại CITY và không có hàng nguy hiểm.

### 4.1. Xác định hợp đồng trước khi sửa

Đối với ví dụ, nghiệp vụ xác nhận:

1. **subtotalVnd** là số nguyên an toàn không âm, tính bằng VND.
2. **zone** là **CITY** hoặc **REMOTE**, **hasHazardousItem** là boolean thuần.
3. Được miễn phí vận chuyển nếu và chỉ nếu **subtotalVnd >= 500_000**, **zone === "CITY"** và **hasHazardousItem === false**.
4. Phí vận chuyển tiêu chuẩn khi không đủ điều kiện là **30.000 VND**.
5. Hai hàm đều trả về số tiền VND, không ghi dữ liệu hoặc phát sự kiện.

Đây là **đặc tả giả định của ví dụ**, không phải chính sách chung của ngành. Hai luồng chỉ nên dùng chung điều kiện nếu đội nghiệp vụ đã xác nhận chúng thật sự áp dụng **cùng một quy tắc**.

### 4.2. Trước: hai đoạn giống nhau nhưng có một khác biệt

~~~ts
export type Zone = "CITY" | "REMOTE";

export type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: Zone;
  hasHazardousItem: boolean;
}>;

const STANDARD_SHIPPING_FEE_VND = 30_000;

export function previewShippingFee(request: ShippingRequest): number {
  const free =
    request.subtotalVnd >= 500_000 &&
    request.zone === "CITY" &&
    !request.hasHazardousItem;

  return free ? 0 : STANDARD_SHIPPING_FEE_VND;
}

export function confirmShippingFee(request: ShippingRequest): number {
  const free =
    request.subtotalVnd > 500_000 &&
    request.zone === "CITY" &&
    !request.hasHazardousItem;

  return free ? 0 : STANDARD_SHIPPING_FEE_VND;
}
~~~

Hai hàm gần như giống hệt. Có thể dễ dàng viết **isFreeShippingEligible()** rồi cho cả hai gọi, nhưng phải dừng để hỏi: **cùng chính sách hay khác chính sách theo ngữ cảnh?** Việc chọn **>=** hoặc **>** làm điều kiện chung sẽ quyết định có thay đổi kết quả của một trong hai hàm hay không.

### 4.3. Phát hiện khác biệt bằng test và nguồn sự thật

Với đúng ngưỡng:

~~~ts
const atThreshold: ShippingRequest = {
  subtotalVnd: 500_000,
  zone: "CITY",
  hasHazardousItem: false,
};

previewShippingFee(atThreshold); // 0
confirmShippingFee(atThreshold); // 30000
~~~

Nếu chỉ quan sát mã hiện hành, đây là **hai hành vi khác nhau**; chưa thể kết luận hàm nào sai. Khi người sở hữu nghiệp vụ xác nhận cả hai phải miễn phí **từ 500.000 đồng trở lên**, bước chốt đơn có lỗi tại điều kiện biên.

**Cần tách hai loại thay đổi:**

1. **Bug fix:** đổi điều kiện ở bước chốt đơn từ **> 500_000** thành **>= 500_000**, với test chứng minh hành vi **mong đợi mới** tại ngưỡng. Việc này **thay đổi hành vi**, không phải refactoring thuần túy.
2. **Refactoring:** sau khi hai hàm đã thực thi cùng chính sách, trích xuất biểu thức dùng chung và giữ hành vi đã được sửa. Đợt thay đổi này có thể được kiểm chứng là không đổi hành vi so với phiên bản sau bug fix.

Nếu không có xác nhận về một chính sách chung, có thể giữ hai điều kiện và đặt tên riêng cho chính sách thay vì ép chung chúng. Việc một công cụ clone báo trùng lặp không đủ để ra quyết định nghiệp vụ.

### 4.4. Sau khi đã sửa lỗi theo đặc tả, trích xuất điều kiện chung

Mã đầy đủ của phương án sau:

~~~ts
export type Zone = "CITY" | "REMOTE";

export type ShippingRequest = Readonly<{
  subtotalVnd: number;
  zone: Zone;
  hasHazardousItem: boolean;
}>;

const STANDARD_SHIPPING_FEE_VND = 30_000;

function isFreeShippingEligible(request: ShippingRequest): boolean {
  return (
    request.subtotalVnd >= 500_000 &&
    request.zone === "CITY" &&
    !request.hasHazardousItem
  );
}

export function previewShippingFee(request: ShippingRequest): number {
  return isFreeShippingEligible(request)
    ? 0
    : STANDARD_SHIPPING_FEE_VND;
}

export function confirmShippingFee(request: ShippingRequest): number {
  return isFreeShippingEligible(request)
    ? 0
    : STANDARD_SHIPPING_FEE_VND;
}
~~~

Giờ điều kiện nghiệp vụ chỉ có **một điểm định nghĩa**. Hai hàm công khai vẫn có cùng tên, chữ ký, kiểu trả về và cách tính phí. Nếu sau này mức tối thiểu được xác nhận đổi thành 600.000 VND cho **cả hai luồng**, nhóm có một nơi để cập nhật chính sách và các test chung. Đây là lợi ích thiết kế khi thực sự có một nguồn sự thật.

Không nên nhầm ví dụ này với khẳng định “mọi chỗ sử dụng ngưỡng 500.000 đều phải gọi chung helper”: ngưỡng đủ điều kiện miễn phí vận chuyển không tự động giống ngưỡng giảm giá, ngưỡng hoàn tiền hay hạn mức tài khoản.

### 4.5. Test nên mô tả hợp đồng, không chỉ sự giống nhau của hai hàm

Ví dụ với **Vitest**, bộ test sau được xây dựng từ đặc tả ở mục 4.1. Test tại đúng ngưỡng sẽ **thất bại với phiên bản chốt đơn ban đầu**; đó là bằng chứng cho bước bug fix. Sau khi sửa lỗi và refactor, cả hai hàm phải vượt qua cùng bộ test.

~~~ts
import { describe, expect, it } from "vitest";
import {
  previewShippingFee,
  confirmShippingFee,
  type ShippingRequest,
} from "./shipping";

const cases: Array<{
  name: string;
  input: ShippingRequest;
  expected: number;
}> = [
  {
    name: "dưới ngưỡng",
    input: {
      subtotalVnd: 499_999,
      zone: "CITY",
      hasHazardousItem: false,
    },
    expected: 30_000,
  },
  {
    name: "đúng ngưỡng",
    input: {
      subtotalVnd: 500_000,
      zone: "CITY",
      hasHazardousItem: false,
    },
    expected: 0,
  },
  {
    name: "trên ngưỡng",
    input: {
      subtotalVnd: 500_001,
      zone: "CITY",
      hasHazardousItem: false,
    },
    expected: 0,
  },
  {
    name: "vùng xa",
    input: {
      subtotalVnd: 700_000,
      zone: "REMOTE",
      hasHazardousItem: false,
    },
    expected: 30_000,
  },
  {
    name: "có hàng nguy hiểm",
    input: {
      subtotalVnd: 700_000,
      zone: "CITY",
      hasHazardousItem: true,
    },
    expected: 30_000,
  },
];

describe.each([
  ["preview", previewShippingFee],
  ["confirm", confirmShippingFee],
] as const)("%s shipping fee", (_label, fee) => {
  it.each(cases)("$name", ({ input, expected }) => {
    expect(fee(input)).toBe(expected);
  });
});
~~~

Đừng chỉ kiểm tra **previewShippingFee(x) === confirmShippingFee(x)**. Nếu cả hai cùng dùng sai một biểu thức, test so sánh vẫn xanh. Cần có kỳ vọng độc lập từ hợp đồng, test biên và các trường hợp làm mỗi nhánh điều kiện thay đổi kết quả.

## 5. Phát hiện các biến thể gần giống có hệ thống

### 5.1. Bắt đầu từ khái niệm và tín hiệu thay đổi

Đọc một yêu cầu thực tế như “thay ngưỡng miễn phí vận chuyển”. Tìm các vị trí sử dụng **ngưỡng**, **cờ miễn phí** hoặc **quy tắc đủ điều kiện**; đừng giới hạn vào tên hàm hoặc một file. Hãy tìm các cách diễn đạt tương đồng về mặt nghiệp vụ:

- **freeShipping**, **waiveShippingFee**, **shippingEligible**;
- **subtotalVnd**, **cartTotal**, **orderAmount**;
- so sánh với **500_000**, một hằng số cấu hình hoặc phương thức **isEligible()**;
- các nhánh quyết định phí bằng **0**, thêm dòng giảm trừ hoặc bỏ qua bước tính phí.

Việc thấy một literal giống nhau chưa đủ: con số 500.000 có thể xuất hiện trong nhiều chính sách độc lập. Cần tìm **quy tắc nào thực sự đang được thể hiện**.

### 5.2. Tìm từ khóa, hằng số và phần cấu trúc giống nhau

Trong một repository có công cụ **ripgrep**, các lệnh tìm kiếm *minh họa* có thể là:

~~~bash
rg -n "freeShipping|waiveShipping|shippingEligible" src
rg -n "500_000|500000" src
rg -n "subtotalVnd|hasHazardousItem|zone" src
rg -n ">=|>" src/shipping
~~~

Lệnh cuối có thể trả về nhiều kết quả không liên quan; nó hữu ích hơn khi đã khoanh vùng thư mục. Với dự án lớn, kết hợp tìm kiếm theo **literal**, **tên trường**, **tên chính sách**, **điểm gọi** và **lịch sử commit** thường hiệu quả hơn cố tìm một mẫu text duy nhất.

**Lưu ý:** các lệnh trên là ví dụ cách chẩn đoán, không phải kết quả quét từ một repository cụ thể.

### 5.3. So sánh có cấu trúc thay vì chỉ nhìn diff

Đối với mỗi cặp ứng viên, ghi lại:

| Thuộc tính | Đoạn A | Đoạn B | Ý nghĩa khác biệt |
| --- | --- | --- | --- |
| Nguồn dữ liệu | Subtotal trước thuế | Subtotal trước thuế | Có thể dùng chung cùng loại số tiền |
| Ngưỡng | **>= 500_000** | **> 500_000** | Khác tại đúng ngưỡng |
| Khu vực | **CITY** | **CITY** | Trùng phạm vi |
| Hàng nguy hiểm | **!hasHazardousItem** | **!hasHazardousItem** | Trùng điều kiện loại trừ |
| Đầu ra | Phí dự kiến | Phí được chốt | Cần xác nhận hai luồng dùng cùng chính sách |
| Chủ sở hữu quy tắc | Nhóm giao hàng | Nhóm giao hàng (nếu được xác minh) | Cùng owner là tín hiệu ủng hộ hợp nhất |
| Lỗi và side effect | Thuần, trả number | Thuần, trả number | Dễ so sánh hành vi hơn luồng có I/O |

Nếu hai đoạn cùng cú pháp nhưng một bên dùng **subtotal sau thuế**, bên kia dùng **subtotal trước thuế**, chúng không được xem là tương đương chỉ vì đều có **>= 500_000**. Cần làm rõ dữ liệu được đo và ý nghĩa của từng nhánh.

### 5.4. Dùng AST hoặc công cụ phát hiện clone làm bộ lọc ứng viên

Các công cụ phân tích mã có thể hỗ trợ:

1. Chuẩn hóa khoảng trắng/comment để phát hiện Type 1.
2. Token hóa và tạm thay identifier/literal để tìm Type 2.
3. Phân tích cây cú pháp trừu tượng (**AST**) hoặc chuỗi token có dung sai để phát hiện Type 3.
4. So sánh luồng dữ liệu, mẫu điều kiện hoặc kết quả thực thi để gợi ý các trường hợp gần Type 4.

Không có công cụ nào chỉ từ hình dạng code có thể kết luận chắc chắn **hai chính sách nghiệp vụ là một**. Kết quả tìm clone là **danh sách ứng viên**, cần người đọc đối chiếu đặc tả, caller, test và lịch sử thay đổi. Việc chuẩn hóa quá mạnh đôi khi khiến các đoạn khác nghĩa trông giống nhau, đặc biệt khi bỏ thông tin về literal/ngưỡng hoặc bỏ qua tác dụng phụ.

### 5.5. Xem lịch sử thay đổi để tìm “trùng lặp có hại”

Một câu hỏi thực dụng là: **khi một quy tắc thay đổi, các vị trí này có thường phải sửa đồng thời không?** Ví dụ:

- Nhiều lần cập nhật mức phí vận chuyển đều sửa ở cả **preview** và **confirm**.
- Có một lần chỉ sửa preview, sau đó người dùng báo phí chốt đơn khác phí xem trước.
- Cùng một test nghiệp vụ được lặp gần giống ở hai module nhưng một bộ test thiếu trường hợp biên.

Đây là bằng chứng gợi ý code đang nhân bản **cùng một quyết định**. Tuy nhiên, hai file cùng xuất hiện trong một commit không chứng minh chúng có trách nhiệm trùng: một thay đổi hợp lệ có thể cần sửa API, service và giao diện. Hãy đọc **lý do** thay đổi, không chỉ đếm số file.

## 6. Phân biệt biến thể có chủ đích với khác biệt do quên cập nhật

Không phải mọi biến thể là bug. Có ba tình huống chính:

| Tình huống | Dấu hiệu xác minh | Quyết định phù hợp |
| --- | --- | --- |
| **Cùng chính sách, bị lệch do sao chép** | Cùng yêu cầu/owner; bug hoặc test cho thấy ngưỡng khác nhau là sai | Sửa lỗi có test riêng, sau đó gom phần logic chung nếu có lợi |
| **Cùng phần lõi, khác ngoại lệ có chủ đích** | Phần chung có cùng nguồn đặc tả, ngoại lệ có lý do nghiệp vụ rõ | Trích xuất phần chung, giữ phần khác trong policy/strategy riêng nếu giúp rõ trách nhiệm |
| **Hai chính sách độc lập, hiện trông giống nhau** | Chủ sở hữu, điều kiện áp dụng hoặc lịch thay đổi độc lập | Giữ riêng; có thể thêm tên rõ hơn và test độc lập |

Ví dụ bán lẻ và bán sỉ cùng tính phí 30.000 ở hiện tại **không nhất thiết nên có cùng một hàm tính phí**. Nếu hai bảng giá được quản trị độc lập, một abstraction dùng chung có thể khiến thay đổi bán lẻ gây lỗi bán sỉ.

Ngược lại, nếu tất cả kênh đều có chung quy tắc kiểm tra “địa chỉ giao nằm trong vùng phục vụ” và chỉ khác phụ phí, việc đặt phép kiểm tra vùng vào một chính sách chung có thể hợp lý. Điểm mấu chốt là **xác định phần nào thực sự cùng trách nhiệm**.

## 7. Chọn refactoring đúng sau khi đã chẩn đoán

| Dạng trùng lặp được xác minh | Kỹ thuật có thể cân nhắc | Cần bảo toàn |
| --- | --- | --- |
| Hai khối tính toán thuần có cùng nghiệp vụ | **Extract Function** hoặc **Extract Method** | Đầu vào, đầu ra, thứ tự tính và trường hợp biên |
| Cùng một biểu thức điều kiện xuất hiện nhiều nơi | **Extract Predicate**, đặt tên theo chính sách | Điều kiện true/false ở mọi miền hợp lệ, thứ tự đánh giá và side effect nếu có |
| Một quy tắc được sao chép ở nhiều lớp | Di chuyển về đúng **domain policy/service**, dùng ủy quyền | Public API, dependency, lỗi và bất biến |
| Nhiều đoạn giống nhau nhưng có khác biệt hợp lệ | Trích xuất lõi chung; **Strategy** hoặc tham số hóa khi thực sự cần | Không xóa các quy tắc đặc thù của từng consumer |
| Cùng thuật toán với dữ liệu thuộc một đối tượng khác | **Move Method** khi quyền sở hữu trách nhiệm phù hợp | Encapsulation, bất biến, coupling, thứ tự tác dụng phụ |
| Trùng lặp do một Long Method hoặc Large Class chứa nhiều nhánh | Phân chia trách nhiệm trước, rồi mới trích xuất phần chung | Hợp đồng từng luồng và trạng thái dùng chung |

**Đặt tên theo ngữ nghĩa**, ví dụ **isFreeShippingEligible**, rõ hơn **check1**, **commonCondition** hoặc **sharedBoolean**. Nhưng tên tốt không bù được việc hợp nhất hai chính sách vốn không cùng ý nghĩa.

### 7.1. Đừng tạo “God Helper” để xóa trùng lặp

Một helper dạng:

~~~ts
function checkEligibility(
  amount: number,
  zone: string,
  kind: string,
  isSpecial: boolean,
  isPartner: boolean,
  useLegacyRule: boolean
): boolean {
  // Rất nhiều nhánh cho nhiều chính sách khác nhau.
  return false; // Chỉ minh họa anti-pattern, không phải triển khai.
}
~~~

trông như gom được nhiều điều kiện, nhưng có thể kéo chính sách giao hàng, ưu đãi và quyền truy cập vào cùng một nơi. Mỗi lần một nhóm sửa quy tắc sẽ phải hiểu hoặc test cả các nhánh khác. Tránh tạo “một hàm dùng cho mọi việc” chỉ để giảm độ trùng lặp trong báo cáo của công cụ.

### 7.2. Không đổi thứ tự side effect khi trích xuất

Giả sử điều kiện cũ:

~~~ts
if (isAccountActive(accountId) && reserveQuota(accountId)) {
  activateService(accountId);
}
~~~

Nếu thay bằng một predicate được **cache** hoặc đổi thứ tự gọi **reserveQuota** trước **isAccountActive**, hành vi có thể thay đổi: quota bị giữ dù tài khoản không hoạt động. Trong ví dụ thuần boolean ở phần phí vận chuyển, việc trích xuất điều kiện dễ hơn; với lệnh có I/O, thứ tự, lỗi và khả năng rollback đều thuộc phạm vi kiểm chứng.

### 7.3. Liên hệ với những code smell khác

**Duplicate Code** có thể xuất hiện cùng các dấu hiệu trong module:

- **Long Method:** một hàm dài chứa nhiều nhánh có phép kiểm tra gần giống; có thể cần tách trách nhiệm trước khi xác định phần nào thực sự dùng chung.
- **Large Class:** một lớp lớn lưu nhiều biến thể của cùng policy, hoặc nhiều lớp cùng tự cài đặt một quy tắc; nên kiểm tra quyền sở hữu trách nhiệm.
- **Feature Envy:** logic điều kiện ở service liên tục đọc dữ liệu và bất biến thuộc một đối tượng khác; có thể cân nhắc chuyển phương thức nếu đúng ranh giới miền.
- **Shotgun Surgery:** mỗi lần thay ngưỡng hoặc ngoại lệ phải sửa hàng loạt nơi; lịch sử sửa đồng thời và lỗi bỏ sót là tín hiệu cần xác minh về quy tắc bị phân tán.

Các dấu hiệu có thể liên quan nhưng không suy ra nhau một cách tự động. Một thay đổi hợp lệ đi qua controller, domain và database cũng có thể sửa nhiều tệp mà không nhất thiết là Shotgun Surgery.

## 8. Quy trình kiểm chứng và refactoring an toàn

1. **Ghi nhận dấu hiệu:** vị trí nào có biểu thức gần giống, điểm nào khác nhau, số consumer liên quan.
2. **Đặt giả thuyết:** đây là cùng một quy tắc bị sao chép hay những quy tắc chỉ giống về cú pháp? Nêu bằng chứng có thể bác bỏ giả thuyết.
3. **Tìm nguồn sự thật:** đặc tả nghiệp vụ, người sở hữu policy, tài liệu API, lịch sử thay đổi, issue và test.
4. **So sánh miền đầu vào:** ranh giới **<, =, >**, null, trạng thái, enum, đơn vị, dữ liệu trước/sau thuế và những ngoại lệ đã được thỏa thuận.
5. **Lập test baseline:** kiểm tra cả kết quả hiện hành lẫn kết quả theo yêu cầu. Phân biệt rõ test mô tả bug với test xác định hành vi mong đợi.
6. **Tách sửa lỗi khỏi refactoring:** nếu có sai khác cần sửa, thay đổi hành vi với test riêng trước; chỉ sau đó trích xuất phần đã thống nhất.
7. **Refactor từng bước nhỏ:** tạo hàm hoặc policy có tên rõ, cập nhật caller phù hợp, không đổi public API khi chưa có kế hoạch.
8. **Chạy kiểm tra và review:** test nhánh biên, integration/contract test ở các biên có tác dụng phụ, type-check, diff và các consumer bị ảnh hưởng.
9. **Đánh giá lợi ích:** quy tắc thật sự có một nguồn định nghĩa chưa, việc sửa có dễ hơn không và coupling có tăng không.

Sơ đồ quyết định:

~~~text
Thấy hai khối/điều kiện gần giống
                 |
                 v
  Xác minh ngữ nghĩa và caller
                 |
          +------+------+
          |             |
      Khác policy     Cùng policy
          |             |
      Giữ riêng       Có sai khác?
                    /          \
                  Có            Không
                  |               |
             Bug fix riêng   Baseline test
                  |               |
                  +-------+-------+
                          |
                          v
                 Cân nhắc Extract
                          |
                          v
                   Test + review
~~~

## 9. Dùng test và chỉ số để đánh giá quyết định

### 9.1. Test nào thực sự có giá trị?

- **Boundary tests:** ngay dưới, đúng và ngay trên ngưỡng; kiểm tra **>=** khác **>**.
- **Decision-table tests:** điều kiện kết hợp **AND/OR/NOT**, enum hoặc trạng thái ảnh hưởng đến kết quả.
- **Contract tests:** các caller đang nhận gì, lỗi và tác dụng phụ nào được cam kết.
- **Characterization tests:** ghi nhận hành vi hiện hành của code legacy, kể cả khi chưa rõ nó có đúng yêu cầu hay không.
- **Integration tests:** bảo vệ tương tác database, giao dịch, event, cache hoặc dịch vụ ngoài nếu điều kiện đã bị sao chép qua nhiều tầng.
- **Property-based tests** khi phù hợp: kiểm tra tính chất trên nhiều giá trị hợp lệ, nhưng vẫn cần đặc tả độc lập về tính chất mong đợi.

**Test xanh không tự chứng minh mọi biến thể tương đương.** Test có thể cùng sử dụng một implementation sai hoặc bỏ sót đúng trường hợp phân biệt hai điều kiện. Coverage đo vùng được chạy, không chứng minh điều kiện đã được test bằng assertion có ý nghĩa.

### 9.2. Chỉ số hỗ trợ, không phải thước đo tuyệt đối

| Chỉ số | Câu hỏi giúp trả lời | Giới hạn |
| --- | --- | --- |
| Clone count/clone density | Có bao nhiêu vùng lặp được công cụ phát hiện? | Dễ báo sai, không biết ranh giới nghiệp vụ |
| Số nơi chứa cùng một quy tắc | Một thay đổi policy phải sửa bao nhiêu điểm? | Phải phân biệt cùng chính sách với các chính sách độc lập |
| Change coupling | Các đoạn này thường được sửa cùng nhau không? | Commit cùng lúc không tự chứng minh trùng trách nhiệm |
| Lỗi do cập nhật thiếu | Đã từng có bug vì sửa một bản và bỏ quên bản khác không? | Lịch sử lỗi có thể thiếu dữ liệu |
| Chi phí sửa một yêu cầu tương đương | Sau refactor có ít điểm chỉnh sửa và ít rủi ro hơn không? | Cần so sánh thay đổi có độ khó tương đương |
| Coupling/dependency sau khi gom | Có làm nhiều module cùng phụ thuộc một helper không phù hợp? | Giảm clone nhưng tăng coupling có thể không có lợi |

**Một codebase có thể chủ đích chấp nhận một ít duplication để giữ các chính sách độc lập.** Mục tiêu của refactoring là cải thiện sự rõ ràng, tính nhất quán và khả năng thay đổi, chứ không phải đạt tỷ lệ trùng lặp bằng 0.

## 10. Những bẫy phổ biến khi xử lý near-duplicate

**Thấy cùng ngưỡng rồi kết luận cùng policy.** Hai quy tắc có thể dùng cùng số tiền nhưng khác ý nghĩa, quyền sở hữu và lịch thay đổi.

**Xóa khác biệt nhỏ mà không test điểm biên.** Chỉ đổi **>** thành **>=** đã có thể thay kết quả tại đúng ngưỡng; việc đó cần được mô tả là bug fix hoặc thay đổi yêu cầu nếu có ảnh hưởng đến hành vi.

**Tạo helper dùng quá nhiều cờ.** Một hàm có hàng loạt **isRetail**, **isWholesale**, **useOldRule** có thể trở thành Large Class/Long Method ở dạng khác.

**Bỏ qua thứ tự kiểm tra.** Biểu thức boolean có cùng bảng chân trị khi dùng giá trị thuần vẫn có thể khác khi một vế gây side effect hoặc exception.

**Tin hoàn toàn vào công cụ phát hiện clone.** Công cụ hỗ trợ tìm ứng viên, nhưng không xác định được hợp đồng, bất biến hoặc lý do nghiệp vụ phải tách hai chính sách.

**Gom validation giữa các ranh giới không phù hợp.** Kiểm tra thông tin đầu vào ở controller và bảo vệ invariant ở domain có thể cùng tồn tại có chủ đích; chúng phục vụ các mức bảo đảm khác nhau.

**Chỉ xem test đơn vị của helper mới.** Cần kiểm tra các caller đang sử dụng hàm trước khi trích xuất, đặc biệt nếu logic ảnh hưởng giao dịch, sự kiện hoặc xử lý bất đồng bộ.

## 11. Tình huống tự luyện

### Tình huống A — Khác một toán tử

Hai dịch vụ cùng xét **age >= 18**, nhưng một dịch vụ dùng **age > 18**. Nhóm nói đây là duplicate và muốn hợp nhất ngay.

**Câu hỏi:** Cần thu thập bằng chứng nào và phải phân loại thay đổi ra sao?

**Gợi ý:** Xác định hai dịch vụ có áp dụng cùng quy định tuổi hay không, tuổi được tính theo ngày sinh hay con số đã được làm tròn, và độ tuổi đúng 18 phải được xử lý thế nào. Nếu cùng hợp đồng, sửa **>** thành **>=** ở một nơi là thay đổi hành vi, cần test rõ. Sau đó mới xem xét trích xuất logic chung.

### Tình huống B — Cùng cú pháp nhưng khác chính sách

**isRetailDiscountEligible** và **isPartnerDiscountEligible** đều trả **total >= 1_000_000**. Tuy nhiên, khuyến mãi bán lẻ do marketing quản lý, còn ưu đãi đối tác do hợp đồng thương mại quản lý.

**Câu hỏi:** Có nên đưa cả hai vào một helper **eligibleForDiscount**?

**Gợi ý:** Chưa có đủ căn cứ. Cần tìm hiểu nguồn đặc tả, lịch thay đổi, điều kiện biên và quyền thay đổi độc lập. Một helper chung có thể tạo coupling giữa hai chính sách; giữ riêng và test riêng có thể đúng hơn.

### Tình huống C — Điều kiện được viết lại

Một bên dùng **isVerified && !isSuspended**, bên kia dùng **!(isSuspended || !isVerified)**. Hai trường đều là boolean đã được lấy sẵn.

**Câu hỏi:** Có thể coi biểu thức tương đương không? Điều gì cần xem thêm ở mã thật?

**Gợi ý:** Với dữ liệu boolean thuần, hai biểu thức tương đương về giá trị. Nhưng cần xác minh chúng cùng khái niệm quyền truy cập, cùng miền dữ liệu, có side effect trong cách lấy giá trị hay không, và các caller có contract riêng nào không.

### Tình huống D — Cùng quy tắc xuất hiện trong ba tầng

Controller, OrderService và event consumer đều kiểm tra điều kiện đơn hàng đã thanh toán. Controller dùng **status === "PAID"**; service dùng **status !== "UNPAID"**; consumer dùng **isPaid(order)**.

**Câu hỏi:** Vì sao không thể tự động thay cả ba bằng cùng một biểu thức?

**Gợi ý:** Phải xác định các trạng thái có thể có: **PENDING**, **REFUNDED**, **FAILED**... Điều kiện **!== "UNPAID"** có thể chấp nhận những trạng thái không được coi là đã thanh toán. Đồng thời kiểm tra mỗi tầng đang bảo vệ cùng một quyết định nghiệp vụ hay các hợp đồng khác nhau. Sau khi xác minh và sửa bất nhất có chủ đích, mới xác định vị trí phù hợp để đặt một nguồn chính sách.

### Tình huống E — Công cụ báo trùng 25% mã

Báo cáo clone cho thấy hai module trùng 25% code, nhưng một module quản lý khách hàng cá nhân và module kia quản lý đối tác doanh nghiệp.

**Câu hỏi:** Có thể yêu cầu giảm tỷ lệ trùng xuống dưới 5% không?

**Gợi ý:** Một ngưỡng clone density đơn lẻ không đủ. Cần xem đoạn trùng đại diện cho tiện ích kỹ thuật thật sự dùng chung hay hai chính sách độc lập, tần suất thay đổi, lỗi sửa thiếu và coupling nếu gom. Chỉ thực hiện khi lợi ích bảo trì có căn cứ.

## 12. Phiếu chẩn đoán dành cho reviewer

Khi gặp hai khối mã gần giống trong pull request hoặc code review, có thể ghi nhanh:

~~~text
Vị trí A / vị trí B:
Đặc điểm giống nhau (cấu trúc, điều kiện, dữ liệu, kết quả):
Khác biệt cụ thể (toán tử, ngưỡng, nhánh, side effect):

Giả thuyết H1 - cùng một quy tắc bị sao chép:
Giả thuyết H2 - hai chính sách độc lập hoặc ngoại lệ có chủ đích:
Đặc tả / người sở hữu chính sách:
Các caller và hợp đồng liên quan:

Đầu vào phân biệt hai biến thể:
Test biên / test tích hợp cần chạy:
Bằng chứng từ lịch sử sửa đổi và lỗi:

Quyết định (giữ riêng / sửa bug / extract phần chung):
Hành vi cần bảo toàn trong bước refactor:
Chỉ số hoặc tín hiệu để đánh giá lợi ích sau thay đổi:
~~~

Nếu chưa có câu trả lời cho “hai đoạn có cùng ngữ nghĩa không?”, kết quả đúng của cuộc điều tra có thể là **chưa đủ bằng chứng để hợp nhất**. Không cần tạo abstraction trước rồi mới đi tìm lý do.

## Ghi nhớ

- **Duplicate Code bao gồm cả biến thể gần giống**, không chỉ đoạn copy/paste giống hệt. Những khác biệt nhỏ như **>** và **>=**, **&&** và **||**, **||** và **??** có thể thay đổi hành vi đáng kể.
- **Điều kiện giống nhau về cú pháp không nhất thiết cùng chính sách**; phải xét nguồn đặc tả, chủ sở hữu, miền đầu vào, caller và lịch thay đổi.
- **Phát hiện là bước tạo ứng viên.** Tìm kiếm text, so sánh AST/token, lịch sử commit, bảng quyết định và test bổ sung cho nhau; không một chỉ số clone nào thay thế được hiểu biết nghiệp vụ.
- **Phân biệt sửa lỗi với refactoring.** Sửa một nhánh sai để đạt hợp đồng mong đợi là thay đổi hành vi; trích xuất logic chung sau đó mới là bước tái cấu trúc bảo toàn hành vi.
- **Chỉ trích xuất phần thực sự cùng trách nhiệm**, đặt tên theo ý định và bảo vệ điều kiện biên, thứ tự đánh giá, lỗi, side effect cùng API của caller.
