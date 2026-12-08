# Tái cấu trúc (refactoring) là gì và yêu cầu bảo toàn hành vi

Trong quá trình phát triển phần mềm, có những đoạn mã vẫn chạy đúng nhưng ngày càng khó hiểu, khó kiểm thử và khó thay đổi. Một hàm quá dài, một lớp gánh quá nhiều trách nhiệm hoặc cùng một quy tắc được sao chép ở nhiều nơi có thể là **code smell**: dấu hiệu cần điều tra về chất lượng thiết kế. **Refactoring** là cách cải thiện cấu trúc mã khi đã có đủ căn cứ, trong khi giữ nguyên những gì hệ thống cam kết thể hiện ra bên ngoài.

Bài học này thuộc phần **Tổng quan Code Smell**. Mục tiêu là hiểu chính xác refactoring và yêu cầu bảo toàn hành vi, biết phân biệt nó với sửa lỗi hoặc bổ sung tính năng, đồng thời biết dùng ngữ cảnh, test và chỉ số để quyết định khi nào nên tái cấu trúc. Những mùi mã như *Long Method, Large Class, Duplicate Code, Feature Envy* và *Shotgun Surgery* là ví dụ xuyên suốt; bản thân sự xuất hiện của một mùi mã chưa đủ để kết luận phải sửa ngay.

## 1. Refactoring là gì?

**Refactoring (tái cấu trúc mã)** là thay đổi tổ chức bên trong của phần mềm nhằm giúp mã dễ đọc, dễ hiểu, dễ kiểm thử hoặc dễ bảo trì hơn, **mà không cố ý làm thay đổi hành vi quan sát được theo hợp đồng hiện hành**.

Ví dụ: tách một khối tính giá trong hàm dài thành các hàm nhỏ có tên rõ ràng; chuyển một phương thức đang thao tác chủ yếu trên dữ liệu của lớp khác về đúng lớp sở hữu dữ liệu; hoặc gom những đoạn mã lặp thật sự cùng một quy tắc vào một chỗ. Người sử dụng chức năng vẫn nhận cùng kết quả và cùng các tác động đã được cam kết.

Phân biệt ba loại công việc thường bị trộn lẫn:

| Công việc | Mục đích chính | Hành vi mong đợi |
| --- | --- | --- |
| **Refactoring** | Cải thiện cấu trúc, trách nhiệm và khả năng thay đổi | Giữ nguyên theo hợp đồng đang áp dụng |
| **Sửa lỗi (bug fix)** | Sửa một hành vi sai so với yêu cầu | Có thay đổi hành vi ở trường hợp gây lỗi |
| **Phát triển tính năng** | Thêm hoặc thay đổi yêu cầu nghiệp vụ | Có thêm hoặc thay đổi hành vi theo đặc tả mới |

Cả ba đều có thể cùng xuất hiện trong một đợt phát triển, nhưng nên tách chúng thành những thay đổi dễ kiểm chứng. Nếu vừa đổi cấu trúc vừa đổi thuật toán tính tiền, khi một test thất bại sẽ khó biết nguyên nhân đến từ đâu.

## 2. “Bảo toàn hành vi” chính xác là bảo toàn điều gì?

Hành vi là những gì một người dùng, hệ thống tích hợp hoặc thành phần gọi có thể **quan sát và dựa vào** trong phạm vi hợp đồng. Với cùng đầu vào hợp lệ và cùng điều kiện liên quan, phiên bản trước và sau refactoring phải thể hiện kết quả tương đương.

Có thể diễn đạt mục tiêu này bằng ký hiệu:

\[
\operatorname{Obs}(P, x, e) = \operatorname{Obs}(P', x, e)
\]

Trong đó, \(P\) là mã trước khi sửa, \(P'\) là mã sau khi sửa, \(x\) là đầu vào thuộc miền được hỗ trợ, \(e\) là các điều kiện môi trường có liên quan và \(\operatorname{Obs}\) là phần hành vi mà hợp đồng cho phép quan sát. Đây là **mục tiêu thiết kế**, không phải điều mà vài test tự động có thể chứng minh tuyệt đối.

Tùy hệ thống, hành vi cần giữ gồm:

- **Giá trị trả về:** kết quả tính toán, nội dung phản hồi API, cách làm tròn, thứ tự phần tử khi thứ tự có ý nghĩa, định dạng ngày giờ và dữ liệu tuần tự hóa.
- **Trạng thái và tác dụng phụ:** dữ liệu lưu vào cơ sở dữ liệu, số lần ghi, sự kiện phát ra, thông báo gửi đi, giao dịch hoặc cập nhật trạng thái.
- **Điều kiện lỗi:** trường hợp chấp nhận/từ chối dữ liệu, loại lỗi, mã HTTP, thông báo lỗi nếu bên ngoài phụ thuộc vào nó và thời điểm xảy ra lỗi khi có ý nghĩa đối với hợp đồng.
- **Giao diện tương tác:** tên, chữ ký, khả năng truy cập và cách sử dụng API công khai; những lời gọi từ thành phần khác phải tiếp tục hoạt động.
- **Đặc tính vận hành được cam kết:** chẳng hạn tính nguyên tử của giao dịch, quyền truy cập, thứ tự xử lý sự kiện hoặc giới hạn thời gian nếu các yếu tố đó là một phần của yêu cầu.

Không nhất thiết phải giữ nguyên tên biến cục bộ, bố cục tệp, số dòng, cấu trúc hàm private hay số lần gọi hàm nội bộ. Đó thường là các chi tiết triển khai mà refactoring có thể thay đổi. Ngược lại, không nên mặc định log, thứ tự truy vấn hoặc kết quả xử lý đồng thời là “nội bộ”: nếu có người dùng hoặc hệ thống giám sát dựa vào chúng, cần xác định rõ hợp đồng trước khi sửa.

**Lưu ý về phạm vi:** “giữ nguyên hành vi” không có nghĩa mọi lần chạy phải có thời gian thực thi từng mili giây giống hệt nhau. Tuy nhiên, một refactoring làm vượt ngưỡng độ trễ đã cam kết, phá tính tương thích hoặc thay đổi kết quả trong tình huống đồng thời không thể coi là an toàn chỉ vì các test đầu ra đơn giản vẫn xanh.

## 3. Ví dụ: tách hàm dài mà không đổi quy tắc tính tiền

Giả sử hệ thống tính số tiền cần thanh toán của giỏ hàng. Quy tắc hiện tại là cộng `unitPrice * quantity` theo thứ tự các dòng hàng, giảm 10% với mã `SAVE10` khi tổng trước giảm giá đạt ít nhất 500.000, rồi làm tròn **một lần ở cuối** bằng `Math.round`.

### Trước khi refactoring

```ts
type CartLine = {
  unitPrice: number;
  quantity: number;
};

type DiscountCode = "NONE" | "SAVE10";

export function calculatePayable(
  lines: readonly CartLine[],
  code: DiscountCode
): number {
  let subtotal = 0;
  for (const line of lines) {
    subtotal += line.unitPrice * line.quantity;
  }

  const discount =
    code === "SAVE10" && subtotal >= 500_000
      ? subtotal * 0.1
      : 0;

  return Math.round(subtotal - discount);
}
```

Hàm còn ngắn, nhưng đã chứa ba thao tác khác nhau: cộng tiền, tính giảm giá và tính số phải trả. Nếu logic sau này phức tạp hơn, đây là một điểm hợp lý để cân nhắc **Extract Function**. Không cần tách chỉ vì hàm có một số dòng nhất định; quyết định phụ thuộc vào mức độ dễ hiểu và tần suất thay đổi thực tế.

### Sau khi refactoring

```ts
type CartLine = {
  unitPrice: number;
  quantity: number;
};

type DiscountCode = "NONE" | "SAVE10";

function calculateSubtotal(lines: readonly CartLine[]): number {
  let subtotal = 0;
  for (const line of lines) {
    subtotal += line.unitPrice * line.quantity;
  }
  return subtotal;
}

function calculateDiscount(
  subtotal: number,
  code: DiscountCode
): number {
  return code === "SAVE10" && subtotal >= 500_000
    ? subtotal * 0.1
    : 0;
}

export function calculatePayable(
  lines: readonly CartLine[],
  code: DiscountCode
): number {
  const subtotal = calculateSubtotal(lines);
  const discount = calculateDiscount(subtotal, code);
  return Math.round(subtotal - discount);
}
```

Hai hàm mới diễn tả rõ hai quy tắc con. Bản sau vẫn giữ nguyên chữ ký công khai của `calculatePayable`, thứ tự cộng, ngưỡng 500.000, tỉ lệ 10% và điểm làm tròn cuối cùng. Việc tách hàm có mục tiêu làm rõ trách nhiệm; nó không bổ sung chính sách giảm giá mới.

### Kiểm chứng bằng test hành vi

Với Vitest, có thể viết các test trước khi di chuyển mã và chạy lại nguyên bộ sau mỗi thay đổi:

```ts
import { describe, expect, it } from "vitest";
import { calculatePayable } from "./cart";

describe("calculatePayable", () => {
  it("không giảm giá khi chưa đạt ngưỡng", () => {
    expect(
      calculatePayable([{ unitPrice: 199_990, quantity: 2 }], "SAVE10")
    ).toBe(399_980);
  });

  it("giảm đúng 10% tại ngưỡng 500.000", () => {
    expect(
      calculatePayable([{ unitPrice: 250_000, quantity: 2 }], "SAVE10")
    ).toBe(450_000);
  });

  it("không giảm giá khi mã là NONE", () => {
    expect(
      calculatePayable([{ unitPrice: 500_000, quantity: 1 }], "NONE")
    ).toBe(500_000);
  });

  it("giữ cách làm tròn tại bước cuối", () => {
    expect(
      calculatePayable([{ unitPrice: 500_005, quantity: 1 }], "SAVE10")
    ).toBe(450_005);
  });

  it("xử lý giỏ hàng rỗng", () => {
    expect(calculatePayable([], "SAVE10")).toBe(0);
  });
});
```

Các test trên kiểm tra những trường hợp quan trọng của quy tắc: sát ngưỡng, đúng ngưỡng, không dùng mã giảm giá, làm tròn và đầu vào rỗng. Ở hệ thống thực tế cần bổ sung test cho **miền đầu vào được hỗ trợ**, chẳng hạn số lượng lớn, độ chính xác tiền tệ, dữ liệu không hợp lệ hoặc tương tác với dịch vụ bên ngoài nếu có. Ví dụ dùng `number` để tập trung vào kỹ thuật refactoring; không nên suy ra rằng số thực dấu phẩy động luôn phù hợp cho mọi ứng dụng tài chính.

### Thay đổi nào trong ví dụ sẽ không còn là refactoring thuần túy?

| Thao tác | Tác động | Kết luận |
| --- | --- | --- |
| Tách phép cộng vào `calculateSubtotal` mà giữ nguyên phép tính và thứ tự | Kết quả theo quy tắc không đổi | Refactoring |
| Đổi ngưỡng từ `500_000` xuống `400_000` | Những giỏ từ 400.000 đến dưới 500.000 được giảm giá mới | Thay đổi nghiệp vụ |
| Đổi `Math.round` thành `Math.floor` | Các trường hợp có phần thập phân có thể cho số tiền khác | Thay đổi hành vi |
| Làm tròn từng dòng hàng trước khi cộng | Có thể tạo tổng khác với làm tròn một lần cuối cùng | Thay đổi hành vi |

Một thay đổi có thể là cải thiện hợp lý về nghiệp vụ nhưng vẫn **không** thuộc refactoring nếu làm đổi hành vi. Cần đặt tên và kiểm thử đúng loại thay đổi để người review hiểu điều gì đã được cho phép khác đi.

## 4. Nhận diện code smell để chọn hướng refactoring

Trong module về code smell, các dấu hiệu thiết kế hỗ trợ việc đặt câu hỏi: *đâu là trách nhiệm đang bị đặt sai, điều gì khiến việc thay đổi trở nên nguy hiểm, và có bằng chứng nào cho thấy cần sửa?* Bảng sau nêu các giả thuyết cần kiểm tra, không phải công thức áp dụng máy móc.

| Code smell | Dấu hiệu cần xác minh trong ngữ cảnh | Kỹ thuật có thể cân nhắc | Rủi ro bảo toàn hành vi cần chú ý |
| --- | --- | --- | --- |
| **Long Method** | Một hàm thực hiện nhiều bước khó đặt tên; sửa một quy tắc phải đọc nhiều nhánh không liên quan | **Extract Function**, tách bước tính toán và tác dụng phụ | Thứ tự thực thi, `return` sớm, xử lý ngoại lệ và trạng thái biến dùng chung |
| **Large Class** | Một lớp gánh nhiều lý do để thay đổi; các nhóm phương thức ít liên quan nhưng cùng sửa trong một lớp | **Extract Class**, phân chia trách nhiệm | API công khai, vòng đời đối tượng, trạng thái chia sẻ và tương tác giữa các phương thức |
| **Duplicate Code** | Cùng một quy tắc xuất hiện nhiều nơi và thường phải sửa đồng thời | **Extract Function**, hợp nhất logic có cùng ý nghĩa | Hai đoạn chỉ giống bề ngoài nhưng khác điều kiện biên hoặc chính sách nghiệp vụ |
| **Feature Envy** | Một phương thức sử dụng nhiều dữ liệu của đối tượng khác hơn dữ liệu của chính nó | **Move Method**, đưa hành vi về nơi có trách nhiệm phù hợp | Quyền truy cập, bất biến đối tượng, phụ thuộc và thứ tự tác dụng phụ |
| **Shotgun Surgery** | Một yêu cầu nhỏ thường xuyên dẫn đến sửa nhiều tệp/lớp rải rác | Gom quy tắc về một nơi, **Move Method** hoặc tái thiết kế ranh giới module | Hợp đồng giữa các thành phần, luồng sự kiện, phiên bản API và phạm vi giao dịch |

Ví dụ, hai đoạn kiểm tra quyền truy cập giống nhau về cú pháp nhưng áp dụng cho hai vai trò có quy định khác nhau chưa chắc là **Duplicate Code** cần gom ngay. Tương tự, một lớp dài do nhiều loại dữ liệu được sinh tự động không nhất thiết có vấn đề trách nhiệm như một *Large Class* thay đổi liên tục cùng nhiều nhóm chức năng.

Trước khi quyết định, cần hỏi: đoạn mã này thay đổi bao lâu một lần; lỗi nào từng phát sinh; các thành phần nào phụ thuộc vào nó; test đang che phủ hành vi nào; phép tách dự kiến có làm ranh giới trách nhiệm rõ hơn không? **Smell là tín hiệu để điều tra, không phải bằng chứng rằng thiết kế chắc chắn sai.**

## 5. Quy trình refactoring an toàn

1. **Xác định mục tiêu cụ thể.** Ví dụ: tách phần tính giảm giá khỏi hàm xử lý đơn hàng vì hai quy tắc có vòng đời thay đổi khác nhau. Tránh mục tiêu mơ hồ như “làm mã sạch hơn”.
2. **Lập đường cơ sở (baseline).** Đọc yêu cầu, các caller và contract; ghi nhận test hiện có, hành vi quan trọng, lỗi đã biết và chỉ số cần so sánh. Với code legacy thiếu test, viết *characterization tests* ghi nhận hành vi thực tế trước khi đổi cấu trúc.
3. **Khoanh vùng ảnh hưởng.** Liệt kê đầu vào, kết quả, trạng thái bị ghi, ngoại lệ, giao dịch, dependency và API công khai. Xác định điều gì có thể thay đổi bên trong và điều gì bắt buộc giữ nguyên.
4. **Chọn một phép biến đổi nhỏ.** Ví dụ: chỉ Extract Function để tách phép tính, chưa đồng thời thay cấu trúc dữ liệu hoặc tối ưu thuật toán. Dùng tính năng refactor của IDE nếu phù hợp, nhưng vẫn phải review kết quả.
5. **Chạy kiểm tra ngay sau từng bước.** Ưu tiên unit test gần logic, bổ sung integration/contract test cho cơ sở dữ liệu, API, sự kiện và luồng xuyên thành phần. Đối chiếu dữ liệu đầu ra trước/sau bằng cùng bộ đầu vào khi cần.
6. **Đánh giá lợi ích và lưu thay đổi có thể truy vết.** Kiểm tra mục tiêu thiết kế đã cải thiện chưa, test có còn xanh không, diff có dễ review không; nếu không có lợi ích rõ ràng hoặc rủi ro tăng lên, cân nhắc hoàn tác hoặc chọn hướng khác.

Vòng lặp thực hành thường là:

```text
Quan sát smell + xác minh vấn đề
               ↓
Xác định hợp đồng và hành vi hiện tại
               ↓
      Test nền đáng tin cậy
               ↓
   Một bước refactoring nhỏ
               ↓
       Chạy test + review
               ↓
  Đạt mục tiêu? ── Không ──> Xem lại hoặc hoàn tác
               │
              Có
               ↓
     Lưu bước, tiếp tục nếu cần
```

Với phần mềm chưa có test, characterization test giúp giảm rủi ro nhưng có thể vô tình “đóng băng” một lỗi đang tồn tại. Nếu phát hiện lỗi, hãy ghi nhận hành vi hiện hành và xử lý bug fix thành thay đổi riêng, có đặc tả mong đợi mới. Refactoring thuần túy không tự động hợp thức hóa hay sửa lỗi cũ.

## 6. Bằng chứng nào giúp xác nhận đã bảo toàn hành vi?

Không có một test đơn lẻ hoặc một chỉ số code quality nào đủ để đảm bảo mọi hành vi đều không đổi. Cần kết hợp nhiều lớp kiểm chứng, theo độ rủi ro của thay đổi.

| Cách kiểm chứng | Trả lời được câu hỏi nào? | Giới hạn cần hiểu |
| --- | --- | --- |
| **Unit test** với trường hợp thường và biên | Quy tắc của hàm/lớp còn trả kết quả mong đợi không? | Có thể bỏ sót phụ thuộc bên ngoài và trường hợp chưa nghĩ tới |
| **Integration/contract test** | Tương tác DB, HTTP, message broker, serializer và API còn đúng không? | Tốn công chuẩn bị và vẫn không phủ hết các kết hợp trạng thái |
| **Characterization/golden-master test** | Với cùng input, kết quả hiện tại trước và sau có khớp không? | Có thể ghi nhận cả bug; snapshot quá rộng dễ giòn và khó giải thích |
| **Review diff, static analysis, type check** | Có đổi nhầm chữ ký, rẽ nhánh, thứ tự tính hoặc phụ thuộc không? | Không chứng minh tương đương hành vi lúc chạy |
| **Chỉ số vận hành và quan sát sau triển khai** | Độ trễ, lỗi, tài nguyên hoặc giao dịch có biến động bất thường không? | Chỉ là bằng chứng bổ sung; cần so sánh trên tải và môi trường tương đương |

Độ bao phủ test (coverage) cao cho thấy nhiều dòng/nhánh đã được chạy, **không tự chứng minh** các kỳ vọng đúng hoặc mọi lỗi đã bị bắt. Test cần có assertion có ý nghĩa, dữ liệu sát các ranh giới và kiểm tra tác dụng phụ thực sự quan trọng. Với logic tiền, ngày giờ, phân quyền hoặc tính đồng thời, những trường hợp biên thường quan trọng hơn việc tăng số lượng test một cách cơ học.

Để đánh giá *lợi ích thiết kế*, có thể theo dõi độ phức tạp của nhánh (cyclomatic complexity), độ lớn phương thức/lớp, mức trùng lặp, mức phụ thuộc, số khu vực phải sửa cho một thay đổi nghiệp vụ và thời gian hiểu/sửa mã. Đây là **chỉ báo để thảo luận**, không phải chỉ tiêu tối ưu bằng mọi giá: tách một hàm thành hàng chục hàm vụn có thể giảm độ dài mỗi hàm nhưng khiến luồng xử lý khó lần theo hơn.

## 7. Những bẫy thường gặp

**Vừa refactor vừa đổi chính sách.** Chẳng hạn chuyển cấu trúc kiểm tra giảm giá rồi “nhân tiện” đổi ngưỡng, cách làm tròn hoặc cách trả lỗi. Khi đó phải ghi nhận đây là thay đổi hành vi và tạo test tương ứng, tốt nhất ở một bước riêng.

**Gộp mã chỉ vì giống chữ.** Hai nhánh trông giống nhau hôm nay có thể đại diện cho hai chính sách độc lập. Hợp nhất quá sớm tạo phụ thuộc khiến sửa quy tắc này làm thay đổi quy tắc kia. Hãy xác minh chúng thực sự cùng trách nhiệm và có xu hướng thay đổi cùng nhau.

**Di chuyển logic có tác dụng phụ mà bỏ qua thứ tự.** Đưa thao tác ghi DB, gửi sự kiện hoặc kiểm tra quyền sang hàm mới có thể làm thay đổi thời điểm lỗi, thứ tự xử lý hoặc tính nguyên tử của giao dịch. Phải kiểm tra luồng thực thi và test ở ranh giới tích hợp.

**Tin vào test xanh một cách tuyệt đối.** Bộ test có thể thiếu trường hợp biên, đầu vào không hợp lệ, race condition hoặc consumer của API ngoài repository. Chọn mức kiểm chứng tương xứng với rủi ro; cân nhắc rollout có giám sát đối với thành phần quan trọng.

**Đo thành công bằng số dòng giảm được.** Việc viết ngắn hơn không tự động làm mã dễ bảo trì hơn. Thành công của refactoring là trách nhiệm rõ hơn, thay đổi nghiệp vụ an toàn hơn, rủi ro lan truyền thấp hơn và khả năng hiểu hệ thống được cải thiện.

## 8. Tình huống tự kiểm tra

Một hàm `createOrder` hiện thực hiện kiểm tra giỏ hàng, tính giá, trừ tồn kho, lưu đơn và gửi sự kiện. Nhóm muốn tách thành các hàm nhỏ. Hãy tự trả lời:

1. Những đầu ra, lỗi và tác dụng phụ nào cần được ghi nhận trước khi tách?
2. Nếu trước đây lưu đơn thất bại thì không được phát sự kiện, phép tách nào có nguy cơ phá quy tắc này?
3. Test đơn vị kiểm tra tổng tiền đã đủ chưa? Cần thêm kiểm tra tích hợp nào cho tồn kho, giao dịch và sự kiện?
4. Nếu nhóm muốn sửa luôn quy tắc giảm giá đang sai, nên tổ chức thay đổi đó thế nào để dễ review và xác định nguyên nhân lỗi?

**Gợi ý đối chiếu:** cần xác định hợp đồng của việc tạo đơn, tính nguyên tử của thay đổi tồn kho/lưu đơn, điều kiện phát sự kiện, các lỗi và trạng thái có thể quan sát. Test tổng tiền là cần nhưng chưa đủ: phải kiểm chứng kết quả và tác dụng phụ khi thành công lẫn khi xảy ra lỗi giữa chừng. Việc sửa quy tắc giảm giá là bug fix hoặc thay đổi yêu cầu, nên có test diễn tả hành vi mới và được tách rõ khỏi bước di chuyển mã.

## Ghi nhớ

- Refactoring cải thiện **cấu trúc bên trong** trong khi giữ nguyên **hành vi được cam kết**; thay đổi kết quả nghiệp vụ hoặc sửa lỗi phải được nhận diện riêng.
- Code smell như Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery chỉ ra **nơi cần điều tra**, không tự ra lệnh áp dụng một kỹ thuật cụ thể.
- Cần hiểu hợp đồng, bổ sung test thích hợp, thay đổi từng bước nhỏ và xem xét cả **kết quả lẫn tác dụng phụ** để giảm rủi ro.
- Các chỉ số thiết kế và test giúp cung cấp bằng chứng, nhưng quyết định refactoring cuối cùng phải dựa trên ngữ cảnh và khả năng bảo trì thực tế.
