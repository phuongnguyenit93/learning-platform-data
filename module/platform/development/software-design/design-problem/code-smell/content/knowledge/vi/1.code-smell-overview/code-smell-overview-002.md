# Phân biệt code smell với lỗi chức năng, lỗi bảo mật và lỗi định dạng

Trong một lần review, lập trình viên có thể gặp một hàm dài 200 dòng, một phép tính trả về số tiền sai, một câu truy vấn SQL ghép trực tiếp dữ liệu đầu vào và một đoạn mã thụt lề lộn xộn. Cả bốn đều đáng chú ý, nhưng chúng **không cùng bản chất**. Nếu gọi tất cả là “code smell”, nhóm phát triển có thể ưu tiên sai: mải tách hàm trong khi chức năng đang tính sai hoặc dữ liệu người dùng đang bị đe dọa.

Bài học thuộc chương **Tổng quan Code Smell**, trong phạm vi **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**. Mục tiêu của module là nhận diện các dấu hiệu như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery**, kiểm chứng rủi ro bằng ngữ cảnh, test và chỉ số, rồi chọn cách refactoring phù hợp. Trước khi học cách sửa từng smell, cần phân biệt nó với ba nhóm vấn đề thường bị nhầm lẫn: **lỗi chức năng**, **lỗ hổng bảo mật** và **lỗi định dạng**.

## 1. Bốn nhóm vấn đề trả lời bốn câu hỏi khác nhau

| Nhóm | Câu hỏi chẩn đoán | Dấu hiệu thường gặp | Bằng chứng nên tìm | Hành động điển hình |
| --- | --- | --- | --- | --- |
| **Code smell** | Cấu trúc hiện tại có làm mã khó hiểu, khó kiểm thử hoặc khó thay đổi không? | Hàm quá nhiều trách nhiệm, lặp logic, phụ thuộc chằng chịt, sửa một quy tắc phải chạm nhiều nơi | Lịch sử thay đổi, độ phức tạp, mức trùng lặp, coupling, test, hiểu biết nghiệp vụ | Đánh giá tác động rồi refactor có kiểm soát |
| **Lỗi chức năng (functional bug)** | Hệ thống có cho kết quả khác hành vi được yêu cầu không? | Tính sai, bỏ sót nhánh xử lý, sai trạng thái, sai kết quả ở giá trị biên | Yêu cầu/đặc tả, ca tái hiện, test thất bại, dữ liệu đầu vào và kết quả thực tế | Sửa hành vi, bổ sung regression test |
| **Lỗ hổng bảo mật (security vulnerability)** | Có đường đi khả thi khiến tác nhân vượt quyền hoặc xâm phạm tính bí mật, toàn vẹn, sẵn sàng không? | Đầu vào không tin cậy đi vào câu lệnh SQL, thiếu kiểm tra quyền, lộ bí mật, cấu hình truy cập sai | Mô hình đe dọa, luồng dữ liệu, cách kiểm soát quyền, phân tích tĩnh/động, kiểm chứng trong môi trường được phép | Khoanh vùng rủi ro và khắc phục bảo mật theo mức độ ảnh hưởng |
| **Lỗi định dạng (formatting/style issue)** | Cách trình bày có lệch quy ước mà không làm đổi ý nghĩa chương trình không? | Khoảng trắng, xuống dòng, dấu ngoặc, thứ tự import theo quy ước, thụt lề | Diff, formatter, linter về style; kiểm tra kết quả không đổi ngữ nghĩa | Chạy formatter hoặc chỉnh quy ước |

Điểm phân biệt chính là **loại rủi ro**. Code smell báo hiệu *chi phí thay đổi trong tương lai* có thể tăng. Bug cho biết *hành vi hiện tại* sai trong điều kiện xác định. Lỗ hổng bảo mật tạo *khả năng bị lợi dụng* và có thể tồn tại ngay cả khi các ca kiểm thử chức năng đều xanh. Lỗi định dạng chủ yếu ảnh hưởng *tính nhất quán khi đọc mã*.

Đây là các **nhãn phân tích**, không phải bốn hộp loại trừ lẫn nhau: cùng một đoạn mã có thể vừa khó bảo trì, vừa tính sai và vừa dễ bị khai thác.

### 1.1. Code smell là tín hiệu cần điều tra

Code smell là dấu hiệu trong thiết kế hoặc cách tổ chức mã có thể gợi ý vấn đề về **cohesion** (mức gắn kết của các trách nhiệm), **coupling** (mức phụ thuộc giữa các thành phần) hoặc khả năng tiến hóa của phần mềm. Ví dụ: một hàm vừa xác thực đơn hàng, tính khuyến mãi, cập nhật tồn kho, ghi cơ sở dữ liệu và gửi email có nhiều lý do để xem xét tách trách nhiệm.

Tuy nhiên, smell **không tự chứng minh có bug**. Một hàm dài nhưng ổn định, nằm ở ranh giới tích hợp và được kiểm thử kỹ có thể chưa cần tách ngay. Ngược lại, hàm chỉ 20 dòng vẫn có thể gây **Feature Envy** nếu nó liên tục truy cập dữ liệu nội bộ của đối tượng khác để quyết định thay đối tượng đó.

Không được coi những quy tắc như “trên 50 dòng là Long Method” hoặc “mọi đoạn trùng nhau đều phải trích xuất” là định luật. Chúng là gợi ý để bắt đầu review; quyết định cuối cùng phải dựa vào ngữ cảnh.

### 1.2. Lỗi chức năng là sai khác so với hợp đồng hành vi

Hợp đồng hành vi có thể được mô tả bằng yêu cầu nghiệp vụ, quy tắc API, ví dụ đầu vào/đầu ra hoặc acceptance test. Một lỗi chức năng cần được diễn đạt rõ:

> Với **đầu vào X** trong **điều kiện Y**, hệ thống phải cho **kết quả A**, nhưng hiện cho **kết quả B**.

Code sạch, ngắn và được format đẹp vẫn có thể sai nghiệp vụ. Việc sửa bug đôi khi thay đổi logic mà không cần refactor cấu trúc; không nên gọi mọi thay đổi logic là “dọn code smell”.

### 1.3. Lỗ hổng bảo mật phụ thuộc vào khả năng bị khai thác và tác động

Một API trả kết quả đúng cho người dùng hợp lệ có thể vẫn cho người chưa được ủy quyền truy cập dữ liệu. Ví dụ, API đọc hóa đơn theo ID nhưng không kiểm tra hóa đơn thuộc về tài khoản đang đăng nhập. Kiểm thử đường đi “hạnh phúc” không phát hiện được thiếu sót này.

Cần xác định **nguồn dữ liệu không tin cậy**, **điểm sử dụng nhạy cảm** (cơ sở dữ liệu, file, lệnh hệ điều hành, HTML, cơ chế phân quyền), **biện pháp kiểm soát** và **ảnh hưởng khả dĩ**. Một cảnh báo của công cụ quét là tín hiệu điều tra; việc xác nhận phải kiểm tra luồng dữ liệu và ngữ cảnh thực tế. Đồng thời, không cần chờ sự cố xảy ra mới xử lý một lỗ hổng đã có cơ sở kỹ thuật rõ ràng.

### 1.4. Lỗi định dạng nói về cách thể hiện

Đoạn mã có dấu cách không nhất quán hoặc xuống dòng khó đọc thường có thể chuẩn hóa bằng Prettier, gofmt, Black hoặc formatter tương ứng với ngôn ngữ của dự án. Lỗi định dạng thuần túy **không thay đổi hành vi**.

Lưu ý: không phải mọi cảnh báo linter đều là lỗi định dạng. Cảnh báo biến chưa khởi tạo, API không an toàn hoặc nhánh không thể chạy có thể liên quan đến correctness; cảnh báo truy cập tài nguyên thiếu kiểm soát có thể liên quan đến bảo mật. Nếu việc “chỉnh style” làm đổi thứ tự thực thi, phạm vi biến, dấu ngoặc điều kiện hoặc cách parser diễn giải chương trình, cần đánh giá nó như **thay đổi hành vi**, không còn là chỉnh định dạng thuần túy.

## 2. Bốn ví dụ phân biệt trên mã nguồn

Các đoạn TypeScript dưới đây minh họa bốn tình huống độc lập. Không cần dùng một nhãn để giải thích tất cả.

### Ví dụ A — Chạy đúng nhưng lặp logic: Duplicate Code

Giả sử hai luồng báo giá và thu tiền cùng dùng **một quy tắc nghiệp vụ**: thành viên được giảm 5% trên tổng tiền hàng.

~~~typescript
type Item = { price: number; quantity: number };

function quoteSubtotal(items: Item[], isMember: boolean): number {
  let total = 0;
  for (const item of items) {
    const amount = item.price * item.quantity;
    total += isMember ? amount * 0.95 : amount;
  }
  return total;
}

function chargeSubtotal(items: Item[], isMember: boolean): number {
  let total = 0;
  for (const item of items) {
    const amount = item.price * item.quantity;
    total += isMember ? amount * 0.95 : amount;
  }
  return total;
}
~~~

Nếu cả hai hàm đều trả đúng kết quả, **chưa có bằng chứng về bug**. Nhưng chính sách giảm giá bị sao chép: khi mức giảm chuyển từ 5% sang 7%, có nguy cơ chỉ một luồng được cập nhật. Đây là **Duplicate Code**; với tần suất thay đổi đủ lớn, nó trở thành vấn đề bảo trì đáng xử lý.

Hướng kiểm chứng và xử lý:

1. Kiểm tra hai luồng **thực sự phải áp dụng cùng quy tắc** hay chỉ đang giống nhau tình cờ; giá báo trước và giá chốt có thể có yêu cầu khác nhau.
2. Đặt test cho giá thường, thành viên, danh sách rỗng, số lượng bằng 0 và quy tắc làm tròn (nếu có).
3. Nếu quy tắc chung được xác nhận, trích xuất phép tính thành một hàm hoặc chính sách miền dùng lại; chạy regression test cho cả hai luồng.

**Kết luận phân loại:** smell được nhận diện từ cấu trúc trùng lặp; lỗi chức năng chỉ xuất hiện nếu một luồng thực tế tính sai yêu cầu.

### Ví dụ B — Ngắn gọn nhưng trả sai: lỗi chức năng

Quy tắc giao hàng: **chỉ đơn có tổng tiền lớn hơn 500.000 đồng** mới được miễn phí vận chuyển.

~~~typescript
function hasFreeShipping(subtotal: number): boolean {
  return subtotal >= 500_000;
}

// Kiểm thử biên theo đặc tả:
expect(hasFreeShipping(500_000)).toBe(false);
// Thực tế nhận true: test thất bại.
~~~

Toán tử phải là lớn hơn (**>**), thay vì lớn hơn hoặc bằng (**>=**). Code chỉ có một dòng, dễ đọc, không cần mang smell nào, nhưng vi phạm đặc tả ở đúng giá trị biên. Đây là **functional bug**; nên sửa điều kiện và giữ test biên để ngăn tái phát.

Với tiền tệ thực tế, còn cần kiểm tra kiểu biểu diễn (ví dụ số nguyên theo đơn vị nhỏ nhất), thuế, chiết khấu và thời điểm áp dụng quy tắc. Các vấn đề này thuộc hợp đồng hành vi, không thể giải quyết chỉ bằng đổi tên biến hay format.

### Ví dụ C — Có thể khai thác dù truy vấn thường vẫn đúng: lỗi bảo mật

Giả sử ứng dụng nhận địa chỉ email từ yêu cầu HTTP rồi tra cứu PostgreSQL:

~~~typescript
// Không an toàn: nối trực tiếp giá trị chưa tin cậy vào SQL.
const sql = "SELECT id FROM accounts WHERE email = '" + email + "'";
const result = await client.query(sql);

// An toàn hơn cho giá trị email: sử dụng tham số truy vấn.
const resultSafe = await client.query(
  "SELECT id FROM accounts WHERE email = $1",
  [email]
);
~~~

Ở ví dụ đầu, đầu vào từ người dùng có thể làm thay đổi cú pháp truy vấn SQL; đây là một đường dẫn đến **SQL injection**. Những ca nhập email hợp lệ vẫn có thể trả đúng bản ghi, nên việc “chạy đúng chức năng” không loại trừ vấn đề bảo mật. Trong PostgreSQL với thư viện hỗ trợ tham số như trên, dùng tham số tách **giá trị dữ liệu** khỏi **cú pháp SQL**. Ký hiệu tham số phụ thuộc driver và hệ quản trị cơ sở dữ liệu.

Cần xác nhận nguồn của biến **email**, driver đang dùng, quyền của tài khoản kết nối và các kiểm soát liên quan; đồng thời kiểm tra phân quyền truy cập bản ghi theo ngữ cảnh nghiệp vụ. Đổi tên hàm, trích xuất hàm hoặc format lại câu SQL **không khắc phục lỗ hổng**.

**Kết luận phân loại:** đây là nguy cơ bảo mật có cơ sở kỹ thuật trực tiếp. Nếu hàm chứa truy vấn còn dài hoặc trùng lặp, các smell đó là nhãn **bổ sung**, không thay thế việc khắc phục bảo mật.

### Ví dụ D — Chỉ thay cách trình bày: lỗi định dạng

~~~typescript
// Trước khi format:
const total=items.reduce((sum,item)=>sum+item.price*item.quantity,0)

// Sau khi format:
const total = items.reduce(
  (sum, item) => sum + item.price * item.quantity,
  0
);
~~~

Với cùng dữ liệu đầu vào và cùng môi trường thực thi, hai cách viết này biểu diễn cùng phép tính. Vấn đề chính là độ nhất quán khi đọc mã; formatter xử lý phù hợp. Nếu tổng tiền bị tính sai vì **price** không đúng đơn vị hoặc do thiếu chính sách làm tròn, đó lại là **bug nghiệp vụ**, dù dòng mã có format hoàn hảo.

**Kết luận phân loại:** thay khoảng trắng, ngắt dòng và dấu chấm phẩy trong ví dụ này là chỉnh style. Khi formatter hoặc sửa tay có khả năng thay ngữ nghĩa ở một ngôn ngữ/ngữ cảnh cụ thể, phải xác minh diff và chạy kiểm thử phù hợp.

## 3. Năm code smell thường gặp và dấu hiệu thực sự cần quan sát

Phân biệt bốn nhóm vấn đề giúp không biến hoạt động refactoring thành “sửa mọi thứ trông có vẻ xấu”. Với năm smell trọng tâm của module:

| Smell | Dấu hiệu đáng điều tra | Rủi ro bảo trì | Cách kiểm chứng theo ngữ cảnh | Hướng refactoring có thể cân nhắc |
| --- | --- | --- | --- | --- |
| **Long Method** | Một hàm gánh nhiều bước và nhiều mức trừu tượng, nhánh lồng nhau khó theo dõi | Khó hiểu đường đi, khó viết test riêng cho từng quy tắc, sửa một nhánh dễ ảnh hưởng nhánh khác | Đọc các trách nhiệm, đo độ phức tạp, xem lỗi và độ bao phủ test | **Extract Function/Method**, đặt tên theo ý nghĩa nghiệp vụ, tách các bước xử lý |
| **Large Class** | Một lớp quản lý nhiều nhóm dữ liệu, nhiều lý do thay đổi độc lập | Coupling cao, khó kiểm thử và phân công trách nhiệm | Xem các nhóm field/method thay đổi cùng nhau, phụ thuộc của lớp và lý do các commit sửa lớp | **Extract Class**, phân chia trách nhiệm theo miền, giữ giao diện hợp lý |
| **Duplicate Code** | Quy tắc giống nhau được duy trì ở nhiều chỗ | Sửa thiếu một bản sao, hành vi phân kỳ | So sánh **ý nghĩa nghiệp vụ**, lịch sử thay đổi, test hai luồng | **Extract Function**, dùng module/chính sách chung khi thực sự chung |
| **Feature Envy** | Hàm liên tục lấy dữ liệu của một đối tượng khác rồi tự tính toán nghiệp vụ của đối tượng đó | Logic nằm xa dữ liệu và bất biến mà nó phải bảo vệ | Xem đối tượng nào sở hữu quy tắc, mức truy cập dữ liệu ngoài, chiều phụ thuộc | **Move Method/Function**, đóng gói hành vi gần dữ liệu nếu ranh giới miền cho phép |
| **Shotgun Surgery** | Một yêu cầu nghiệp vụ nhỏ thường phải chỉnh sửa nhiều file/thành phần | Dễ bỏ sót điểm sửa, tạo khác biệt khó phát hiện giữa các luồng | Lần theo commit cùng thay đổi, điểm gọi, đồ thị phụ thuộc và mức độ lan truyền chỉnh sửa | Gom quy tắc vào một nơi phù hợp, cải thiện abstraction/API, giảm coupling |

Ví dụ, thay chính sách phụ phí cho một khu vực mà phải chỉnh đồng loạt ở bộ tính giá, endpoint, giao diện, job nền và hệ thống gửi email là tín hiệu **Shotgun Surgery** nếu tất cả đang tự thực thi cùng một quy tắc. Tuy nhiên, một thay đổi hợp đồng API đòi hỏi cập nhật test, tài liệu và client tương ứng **không mặc nhiên** là smell: có thể đó là hệ quả chính đáng của ranh giới hệ thống.

Tương tự, lớp có nhiều dòng mã do chứa bảng ánh xạ dữ liệu hoặc mã sinh tự động không nhất thiết là **Large Class** theo nghĩa thiết kế. Một hàm truy vấn dữ liệu đối tượng khác để **điều phối** có thể phù hợp với vai trò ứng dụng; chỉ gọi **Feature Envy** khi hành vi thực sự nên thuộc về đối tượng được truy cập. Những trường hợp này cho thấy số dòng hoặc số lần gọi không đủ để kết luận.

## 4. Khi nhiều vấn đề cùng xuất hiện

Một đoạn mã có thể được gắn **nhiều nhãn**, nhưng cách ưu tiên phải dựa trên hậu quả có căn cứ.

**Tình huống 1: Long Method chứa phép tính sai.** Hàm tính hóa đơn dài 180 dòng và bỏ qua một mức thuế ở giá trị biên. Có hai vấn đề: **bug** đã xác nhận và **Long Method** cần xem xét. Ghi nhận ca tái hiện, viết test cho mức thuế và sửa sai. Sau khi có mạng lưới test đáng tin cậy, cân nhắc tách hàm theo trách nhiệm để giảm rủi ro sửa đổi về sau.

**Tình huống 2: Duplicate Code trong kiểm tra quyền.** Hai endpoint tự sao chép kiểm tra quyền sở hữu tài nguyên; một endpoint bỏ sót điều kiện tenant. Việc lặp mã là **smell**, còn nếu người dùng từ tenant khác có thể truy cập tài nguyên, đó là **lỗ hổng phân quyền**. Khắc phục điều kiện bảo mật và kiểm thử đường truy cập trái phép là ưu tiên; có thể dùng chung một cơ chế authorization sau khi xác nhận chính sách giữa các endpoint tương đồng.

**Tình huống 3: Định dạng che khuất lỗi.** Thụt lề khiến người đọc tưởng một câu lệnh nằm trong nhánh **if**, nhưng cú pháp thực tế đặt nó ngoài nhánh. Độ khó đọc là vấn đề style; việc câu lệnh chạy sai điều kiện là **bug**. Chỉnh khoảng trắng riêng lẻ không sửa được cây cú pháp.

**Tình huống 4: Code “trông nguy hiểm” nhưng chưa đủ bằng chứng.** Một hàm có tên **unsafeParse** hoặc một cảnh báo phân tích tĩnh không tự nó chứng minh có lỗ hổng. Cần xem dữ liệu đến từ đâu, có thể bị kiểm soát hay không, đi vào thao tác nhạy cảm nào, có chặn/kiểm soát thích hợp không. Không được xem một báo cáo cảnh báo chưa xác minh như bằng chứng khai thác thành công; nhưng cũng không được bỏ qua chỉ vì chưa thấy sự cố.

Do các nhãn chồng lấn, một issue tốt có thể ghi:

> **Ảnh hưởng hiện tại:** Người dùng tenant A đọc được hóa đơn của tenant B qua endpoint X khi truyền ID hợp lệ. **Nguyên nhân:** Endpoint X thiếu kiểm tra quyền sở hữu hóa đơn. **Rủi ro bảo trì đi kèm:** Quy tắc quyền được sao chép ở ba endpoint và đã phân kỳ. **Kiểm chứng:** Test truy cập chéo tenant phải bị từ chối; các luồng được phép vẫn hoạt động sau khi sửa.

Cách ghi này rõ ràng hơn một issue chung chung mang tên “Code smell trong hóa đơn”.

## 5. Quy trình phân loại một phát hiện khi review

Áp dụng quy trình sau cho một thay đổi, một cảnh báo scanner hoặc một đoạn mã đáng nghi:

### Bước 1 — Xác định điều đang được bảo vệ

Ghi ngắn gọn **hợp đồng chức năng** (đầu vào, đầu ra, quy tắc biên), **ranh giới tin cậy và quyền truy cập**, cùng **tiêu chuẩn mã nguồn** của dự án. Nếu chưa có tài liệu rõ ràng, đối chiếu domain expert, test hiện có và hành vi được chấp nhận; tránh tự suy diễn quy tắc nghiệp vụ.

### Bước 2 — Tìm sai khác hành vi quan sát được

Hỏi: “Có một ca đầu vào hợp lệ mà kết quả thực tế khác kết quả mong đợi không?” Nếu có, viết một **failing test** hoặc kịch bản tái hiện ngắn, ghi lại điều kiện môi trường và phạm vi ảnh hưởng. Đó là cơ sở xác nhận **functional bug**.

Ví dụ với chính sách miễn phí vận chuyển:

~~~typescript
expect(hasFreeShipping(499_999)).toBe(false);
expect(hasFreeShipping(500_000)).toBe(false);
expect(hasFreeShipping(500_001)).toBe(true);
~~~

Test biên giúp xác định sai ở toán tử so sánh, không phải suy đoán qua cảm giác code “xấu”.

### Bước 3 — Kiểm tra tác động bảo mật độc lập với test chức năng

Xem dữ liệu người dùng đi từ đâu đến đâu; xác định các thao tác nhạy cảm, kiểm tra xác thực, phân quyền, xử lý bí mật, mã hóa, kiểm soát đầu vào và cấu hình. Dùng công cụ phân tích tĩnh/động như **nguồn gợi ý**, rồi xác minh theo ngữ cảnh, tránh thử khai thác trên hệ thống không được phép. Một lỗ hổng có thể tồn tại dù bước 2 không tìm thấy bug.

Nếu có đường tấn công khả thi với tác động đáng kể, xử lý theo quy trình bảo mật của đội và cân nhắc mức độ khẩn cấp trước khi dọn cấu trúc.

### Bước 4 — Phân biệt vấn đề trình bày với thay đổi ngữ nghĩa

Nếu phát hiện chỉ là khoảng trắng, căn lề, xuống dòng hoặc quy ước dấu câu, có thể dùng formatter. Xem diff để chắc chắn những thay đổi thực hiện chỉ là style. Với warning của linter, đọc **ý nghĩa của rule** thay vì coi mọi warning là formatting issue.

### Bước 5 — Đánh giá cấu trúc và chi phí thay đổi

Sau khi ghi nhận correctness và security, tìm lý do cụ thể khiến đoạn mã khó bảo trì:

- Một hàm có bao nhiêu **trách nhiệm** và nhánh quyết định độc lập?
- Mỗi thay đổi nghiệp vụ tương tự trước đây phải sửa ở **bao nhiêu vị trí**?
- Logic lặp có thực sự cùng **quy tắc** hay chỉ có cú pháp giống?
- Dữ liệu và hành vi có ở đúng **ranh giới sở hữu** hay không?
- Test có giúp refactor an toàn, và thay đổi dự kiến mang lại lợi ích gì?

Nếu có tín hiệu thiết kế đáng tin cậy, ghi nhận **smell** cùng bằng chứng và mức ảnh hưởng. Khi cần refactor, ưu tiên các bước nhỏ, test bảo vệ hành vi trước và chạy lại test sau mỗi thay đổi.

### Bước 6 — Ưu tiên theo tác động, không theo vẻ ngoài của code

| Kết quả điều tra | Thứ nên làm trước | Điều cần tránh |
| --- | --- | --- |
| Đường khai thác bảo mật có cơ sở kỹ thuật và có tác động | Khoanh vùng, khắc phục, kiểm thử kiểm soát và tuân theo quy trình xử lý bảo mật | Chỉ trích xuất hàm rồi tuyên bố đã sửa security |
| Bug có ca tái hiện và sai yêu cầu | Sửa hành vi và bổ sung regression test | Đổi cấu trúc lớn trước khi khóa được hành vi mong đợi |
| Smell gây tốn công thay đổi, chưa tìm thấy bug | Ước lượng lợi ích/rủi ro, viết test bảo vệ, refactor từng bước | Đếm số dòng rồi tự động sửa hàng loạt |
| Chỉ sai format | Dùng formatter/linter style theo cấu hình dự án | Trộn thay đổi format trên diện rộng với bản vá hành vi |

Đây là hướng dẫn phân luồng công việc, **không phải thứ tự cứng trong mọi tình huống**. Một bug gây mất dữ liệu nghiêm trọng có thể khẩn cấp hơn một cảnh báo bảo mật chưa xác minh. Mức ưu tiên thực tế còn phụ thuộc phạm vi ảnh hưởng, khả năng bị khai thác, tần suất xảy ra và biện pháp giảm thiểu đang có.

## 6. Sử dụng test và chỉ số đúng mục đích

Chỉ số giúp đặt câu hỏi tốt hơn; chúng **không thay thế** việc hiểu nghiệp vụ.

| Công cụ/chỉ số | Hữu ích khi nào? | Không đủ để kết luận điều gì? |
| --- | --- | --- |
| Unit, integration, end-to-end test | Chứng minh hoặc ngăn tái phát sai lệch chức năng; bảo vệ hành vi trước refactor | Test xanh không chứng minh không có lỗ hổng bảo mật hay smell |
| Test biên và property-based test | Tìm sai sót ở ngưỡng, giá trị rỗng, tính chất bất biến | Không xác nhận được tính đúng đắn nếu đặc tả test sai |
| Static application security testing, dependency scan, kiểm thử bảo mật được phép | Phát hiện luồng dữ liệu nguy hiểm, thư viện có vấn đề, lỗi cấu hình | Một cảnh báo không tự khẳng định mức độ khai thác hoặc tác động |
| Độ phức tạp cyclomatic/cognitive, độ dài hàm/lớp | Gợi ý nơi có nhiều quyết định và khó theo dõi | Vượt ngưỡng không mặc nhiên là Long Method hay Large Class |
| Đo trùng lặp mã | Tìm các đoạn có cùng cấu trúc để kiểm tra | Hai đoạn giống cú pháp chưa chắc phải dùng chung quy tắc |
| Coupling, fan-out, lịch sử co-change | Tìm phụ thuộc lan rộng, điểm thay đổi đồng thời | Nhiều file trong một commit không tự chứng minh Shotgun Surgery |
| Formatter và rule style | Làm mã dễ đọc, giảm nhiễu trong review | Không sửa logic tính toán hoặc kiểm soát bảo mật |

Khi cân nhắc refactoring, có thể ghi lại **đường cơ sở**: số nhánh khó đọc, số nơi phải sửa khi đổi một quy tắc, thời gian cần để viết test, mức trùng lặp, hoặc dữ liệu từ vài thay đổi gần nhất. Sau refactor, xem các chỉ số và mức dễ thay đổi có cải thiện hay không. Không nên tối ưu một con số bằng mọi giá: trích xuất quá nhiều hàm nhỏ có thể làm luồng điều khiển khó theo dõi hơn.

Một quy trình an toàn thường là:

1. Khóa hành vi đúng hiện tại bằng test đặc trưng (characterization test) nếu mã cũ thiếu test.
2. Tách việc **sửa hành vi sai** khỏi việc **tổ chức lại cấu trúc** khi có thể để review rõ mục đích từng thay đổi.
3. Refactor theo bước nhỏ, giữ hợp đồng hành vi và chạy test phù hợp.
4. Kiểm tra thêm hiệu năng, giao dịch, side effect và tương thích API khi các yếu tố này thuộc hợp đồng hệ thống.

Không có test là một **rủi ro khi thay đổi**; điều đó không chứng minh code hiện tại có bug, cũng không chứng minh refactor sẽ an toàn.

## 7. Luyện phân loại tình huống

Đọc từng tình huống, thử gắn nhãn rồi đối chiếu lời giải bên dưới. Một tình huống có thể có nhiều nhãn.

| Tình huống | Nhãn phù hợp | Lý do và bước tiếp theo |
| --- | --- | --- |
| A. Một hàm xuất báo cáo dài 160 dòng, hiện cho kết quả đúng nhưng reviewer rất khó tách các quy tắc lọc và tổng hợp. | **Code smell — Long Method** (cần xác minh) | Xem ranh giới trách nhiệm, độ phức tạp, test và lịch sử sửa lỗi; tách hàm nếu đem lại lợi ích rõ |
| B. Đơn hàng 500.000 đồng được miễn phí vận chuyển dù quy tắc yêu cầu **lớn hơn** 500.000 đồng. | **Functional bug** | Tái hiện ở giá trị biên, sửa điều kiện, thêm regression test |
| C. API xem chi tiết hóa đơn không kiểm tra hóa đơn thuộc tài khoản đã đăng nhập; một người dùng có thể xem hóa đơn người khác qua ID. | **Lỗ hổng bảo mật (kiểm soát truy cập)** | Kiểm tra phân quyền ở phía server và test yêu cầu trái quyền |
| D. Toàn dự án yêu cầu thụt lề hai dấu cách, một file đang thụt bốn dấu; AST và hành vi không thay đổi. | **Lỗi định dạng** | Chạy formatter thống nhất, review diff |
| E. Một kiểm tra phân quyền được sao chép ở bốn API; một bản sao bỏ sót điều kiện tenant. | **Duplicate Code + lỗ hổng bảo mật** nếu dẫn đến truy cập trái quyền | Sửa lỗ hổng, test cách ly tenant rồi cân nhắc gom chính sách chung |
| F. Một yêu cầu đổi cách tính phí phải sửa logic ở sáu dịch vụ; sau một lần sửa, một dịch vụ vẫn trả kết quả cũ. | **Shotgun Surgery + functional bug** | Tái hiện sự khác biệt, sửa luồng bỏ sót; xem lại nơi sở hữu quy tắc |
| G. Linter nhắc thiếu dấu chấm phẩy nhưng mã vẫn đúng; scanner khác phát hiện SQL ghép email từ request. | **Formatting + nguy cơ security riêng biệt** | Xử lý hai phát hiện theo bản chất; không dùng kết quả formatter để đóng cảnh báo bảo mật |

Các đáp án dựa trên dữ kiện đã nêu. Trong dự án thực tế, nhãn “Long Method” hoặc “Shotgun Surgery” vẫn cần xem ngữ cảnh; nhãn bảo mật đòi hỏi xác nhận luồng truy cập và kiểm soát thực tế. Đặc biệt, **bug** và **vulnerability** thường cần bằng chứng hành vi/đường tấn công cụ thể hơn một nhận xét kiểu “đoạn này trông khó đọc”.

## 8. Checklist ngắn trước khi tạo issue hoặc đề xuất refactoring

- **Hành vi:** Có thể mô tả đầu vào, kết quả mong đợi, kết quả thực tế và test tái hiện không?
- **Bảo mật:** Có nguồn không tin cậy, thao tác nhạy cảm, kiểm soát thiếu/sai và tác động khả dĩ không?
- **Định dạng:** Có thể thay đổi thuần túy về cách trình bày mà giữ nguyên ngữ nghĩa không?
- **Thiết kế:** Code smell nào xuất hiện, vì sao nó làm thay đổi sau này tốn công hoặc dễ sai?
- **Bằng chứng:** Kết luận dựa trên test, luồng dữ liệu, lịch sử commit, chỉ số hay chỉ là cảm nhận?
- **Ưu tiên:** Hậu quả và phạm vi thực tế là gì? Có cần sửa lỗi hoặc rủi ro bảo mật trước không?
- **Refactoring:** Ranh giới trách nhiệm nào nên thay đổi, test nào giữ hành vi và lợi ích bảo trì nào sẽ được đo lại?

**Điều cần ghi nhớ:** “Code smell” là **lời mời kiểm tra chất lượng thiết kế**, không phải tên thay thế cho mọi lỗi. Bug được xác nhận bằng **hợp đồng hành vi và sai khác thực tế**; lỗ hổng bảo mật bằng **luồng tấn công và tác động**; lỗi định dạng bằng **quy ước trình bày và tính bất biến ngữ nghĩa**. Phân loại đúng giúp nhóm sửa vấn đề có ảnh hưởng trước và dùng refactoring đúng mục tiêu, thay vì sửa code máy móc theo vẻ ngoài.
