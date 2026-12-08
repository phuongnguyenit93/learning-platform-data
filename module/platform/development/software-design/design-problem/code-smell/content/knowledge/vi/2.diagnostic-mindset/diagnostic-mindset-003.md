# Đặt giả thuyết về dấu hiệu thay vì sửa theo cảm giác

Khi đọc một hàm dài hoặc thấy nhiều đoạn mã giống nhau, phản ứng tự nhiên là muốn tách hàm, gom mã hoặc chuyển trách nhiệm sang lớp khác ngay lập tức. Tuy nhiên, **code smell chỉ là dấu hiệu gợi ý một vấn đề thiết kế**, không phải kết luận rằng mã đã sai hoặc bắt buộc phải sửa. Một đoạn mã trông phức tạp có thể phản ánh quy tắc nghiệp vụ vốn phức tạp; hai đoạn mã giống nhau có thể được duy trì bởi hai nhóm với các chính sách khác nhau.

Trong phần **Tư duy chẩn đoán** của module **SOFTWARE_DESIGN_DESIGN_PROBLEM_CODE_SMELL**, ta học cách chuyển nhận xét cảm tính thành một **giả thuyết có thể kiểm chứng**. Cách làm này áp dụng khi nhận diện Long Method, Large Class, Duplicate Code, Feature Envy và Shotgun Surgery, nhằm phát hiện rủi ro về trách nhiệm và khả năng bảo trì bằng **ngữ cảnh, test và chỉ số**, rồi mới chọn kỹ thuật refactoring thích hợp.

## 1. Từ cảm giác sang câu hỏi kiểm chứng được

Xem ba nhận định:

| Nhận định ban đầu | Vấn đề trong cách diễn đạt | Cách đặt lại thành giả thuyết |
| --- | --- | --- |
| “Hàm này dài quá, phải tách ngay.” | Chỉ dựa vào số dòng; chưa xác định tổn hại | “Hàm xử lý đặt hàng chứa nhiều trách nhiệm thay đổi độc lập, nên mỗi lần đổi quy tắc khuyến mãi phải sửa cả phần thanh toán. Nếu đúng, lịch sử thay đổi và test sẽ cho thấy các phần này thường bị ảnh hưởng chéo.” |
| “Có mã giống nhau, gom lại cho sạch.” | Nhầm tương đồng cú pháp với cùng trách nhiệm | “Hai cách tính phí vận chuyển dùng chung một chính sách về phí cơ bản. Nếu đúng, đặc tả, test và các lần thay đổi phí cơ bản sẽ nhất quán giữa hai luồng.” |
| “Lớp này dùng dữ liệu lớp khác nhiều quá, chuyển method thôi.” | Chưa xem hợp đồng, quyền sở hữu và chi phí phụ thuộc | “Phương thức tính điểm thuộc về đối tượng hồ sơ khách hàng hơn là dịch vụ gọi nó. Nếu đúng, phần lớn dữ liệu và quy tắc được sở hữu ở hồ sơ, việc di chuyển không làm tăng phụ thuộc hay thay đổi hành vi.” |

Một giả thuyết tốt có ba đặc điểm:

1. **Cụ thể:** nêu đoạn mã, luồng nghiệp vụ và tác hại có thể xảy ra thay vì đánh giá chung chung “xấu”, “bẩn” hoặc “khó đọc”.
2. **Có cơ chế giải thích:** chỉ rõ vì sao dấu hiệu có thể gây lỗi, kéo dài thời gian thay đổi, làm lan truyền phụ thuộc hoặc khiến việc kiểm thử khó hơn.
3. **Có thể bị bác bỏ:** chỉ ra quan sát hoặc kết quả thử nghiệm nào sẽ khiến ta từ bỏ nhận định ban đầu.

Mẫu diễn đạt thực dụng:

> Tôi quan sát thấy **[dấu hiệu]** ở **[vị trí/luồng]**. Tôi giả thuyết điều đó gây **[rủi ro cụ thể]** vì **[cơ chế]**. Nếu đúng, tôi kỳ vọng tìm thấy **[bằng chứng]**; nếu quan sát thấy **[bằng chứng ngược]**, tôi sẽ xem xét lại hoặc bác bỏ giả thuyết.

Ví dụ, “hàm có 120 dòng” là **quan sát**; “nó gộp ba trách nhiệm thường thay đổi độc lập” là **giả thuyết**; “ba yêu cầu gần đây sửa những nhánh không liên quan, khiến test thanh toán liên tục phải chỉnh” có thể là **bằng chứng ủng hộ**. Chỉ số số dòng tự nó không chứng minh mối quan hệ nhân quả.

## 2. Phân biệt dấu hiệu, nguyên nhân và hậu quả

Việc chẩn đoán trở nên sai lệch khi ba khái niệm bị xem là một:

- **Dấu hiệu (symptom):** điều nhìn thấy trong cấu trúc mã, ví dụ một phương thức gọi nhiều getter của đối tượng khác hoặc một sửa đổi cần chạm nhiều tệp.
- **Nguyên nhân cần tìm:** trách nhiệm đặt sai chỗ, ranh giới module không hợp lý, quy tắc bị sao chép, thiếu abstraction hoặc sự phức tạp tất yếu của nghiệp vụ.
- **Hậu quả cần xác minh:** lỗi dễ lan sang chỗ khác, chi phí thay đổi cao, khó viết test độc lập, tỷ lệ sửa lại tăng hoặc thời gian hiểu logic kéo dài.

Chuỗi suy luận nên là:

~~~text
Quan sát dấu hiệu
      ↓
Nêu giả thuyết về nguyên nhân và tác hại
      ↓
Tìm bằng chứng ủng hộ + bằng chứng phản chứng
      ↓
Giữ, bác bỏ hoặc điều chỉnh giả thuyết
      ↓
Quyết định có cần thay đổi thiết kế không
      ↓
Nếu refactor: bảo toàn hành vi và kiểm chứng kết quả
~~~

Không phải mọi dấu hiệu đều kéo theo hậu quả đáng kể. Một hàm dài nhưng ổn định, xử lý tuần tự một thuật toán được mô tả rõ và có test đáng tin cậy có thể dễ bảo trì hơn một hàm bị chia thành hàng chục đoạn quá nhỏ. Ngược lại, một hàm ngắn nhưng gọi quá nhiều dịch vụ với tác dụng phụ khó dự đoán có thể có rủi ro cao.

## 3. Cách lập giả thuyết cho năm nhóm code smell phổ biến

| Dấu hiệu | Giả thuyết có thể kiểm chứng | Bằng chứng cần tìm | Điều gì có thể bác bỏ giả thuyết? |
| --- | --- | --- | --- |
| **Long Method** | Một hàm đang gộp các trách nhiệm có lý do thay đổi khác nhau | Số nhóm quy tắc, nhánh, biến trạng thái dùng chung; lịch sử thay đổi; khó khăn khi tạo test | Các bước tạo thành một thuật toán thống nhất; thay đổi thường đi cùng nhau; tách hàm làm luồng khó hiểu hơn |
| **Large Class** | Một lớp đang sở hữu quá nhiều khái niệm nghiệp vụ độc lập | Các cụm thuộc tính/phương thức ít tương tác; nhóm người thay đổi; lịch sử commit và độ lan tỏa của test | Lớp là một aggregate có bất biến chung rõ ràng; tách nó làm hỏng ranh giới nhất quán |
| **Duplicate Code** | Cùng một quy tắc bị duy trì ở nhiều vị trí, dễ sửa thiếu hoặc lệch nhau | Đặc tả, test trường hợp biên, các commit thường sửa tương ứng, lỗi do không đồng bộ | Các đoạn giống cú pháp nhưng có ngữ nghĩa hay lịch thay đổi khác nhau |
| **Feature Envy** | Phương thức đang ở sai nơi sở hữu trách nhiệm, phụ thuộc sâu vào dữ liệu lớp khác | Đối tượng nào giữ bất biến, dữ liệu nào được dùng, mô hình domain và phụ thuộc hiện tại | Phương thức là logic điều phối nhiều đối tượng; di chuyển vào một đối tượng làm tăng coupling hoặc lộ dữ liệu |
| **Shotgun Surgery** | Một thay đổi nghiệp vụ nhỏ bị trải ra qua quá nhiều đơn vị vì trách nhiệm phân tán | Danh sách tệp sửa cho cùng một yêu cầu; kiểu sửa lặp lại; lỗi bỏ sót ở một nơi | Các thay đổi cần thiết ở nhiều ranh giới hợp đồng rõ ràng (API, persistence, UI) và đã được cô lập phù hợp |

Các kỹ thuật như **Extract Function**, **Extract Class**, **Move Method** hay gom quy tắc dùng chung chỉ là **phương án sau chẩn đoán**. Cần hỏi “cấu trúc mới giải quyết rủi ro nào?” trước khi hỏi “dùng thao tác refactor nào?”.

## 4. Ví dụ xuyên suốt: mã trùng lặp có thật sự cùng một quy tắc?

Xét hai phương thức tính phí giao hàng, một cho khách bán lẻ và một cho khách bán sỉ. Chúng có một đoạn giống nhau về phí theo trọng lượng:

~~~ts
type Order = {
  weightKg: number;
  totalVnd: number;
  hasFreeShippingContract: boolean;
};

function retailShippingFee(order: Order): number {
  const baseFee = order.weightKg <= 2 ? 30_000 : 50_000;
  return order.totalVnd >= 500_000 ? 0 : baseFee;
}

function wholesaleShippingFee(order: Order): number {
  const baseFee = order.weightKg <= 2 ? 30_000 : 50_000;
  return order.hasFreeShippingContract ? 0 : baseFee;
}
~~~

Người đọc có thể lập tức muốn gom hai hàm thành một hàm tính phí tổng quát. Nhưng hai hàm trên khác nhau ở **điều kiện miễn phí vận chuyển**: bán lẻ phụ thuộc tổng đơn hàng; bán sỉ phụ thuộc hợp đồng. Việc gom toàn bộ logic có thể khiến một quy tắc được sửa gây ảnh hưởng đến quy tắc còn lại.

### Bước A: Viết giả thuyết cạnh tranh

- **H1 — có trùng lặp trách nhiệm:** công thức *phí cơ bản theo trọng lượng* là một quy tắc dùng chung; việc sao chép có thể khiến một bên quên cập nhật khi biểu phí thay đổi.
- **H2 — hai chính sách cần độc lập:** dù phí hiện tại trùng nhau, kênh bán lẻ và bán sỉ có chủ sở hữu/quy tắc biến động khác nhau; gom sớm sẽ làm tăng phụ thuộc và gây khó khăn khi hai biểu phí phân kỳ.

Đây là hai khả năng cần kiểm tra, không phải hai kết luận về hệ thống. Có thể chỉ H1 đúng, chỉ H2 đúng, cả hai đúng ở những phạm vi khác nhau hoặc chưa có đủ dữ liệu.

### Bước B: Lập bảng điều cần đo và hỏi

| Câu hỏi kiểm chứng | Cách thu thập | Ý nghĩa đối với quyết định |
| --- | --- | --- |
| Biểu phí cơ bản của hai kênh có cùng nguồn quy định không? | Hỏi chủ sở hữu nghiệp vụ, đọc tài liệu yêu cầu được phê duyệt | Cùng quy định là tín hiệu mạnh ủng hộ gom riêng phần tính phí cơ bản |
| Trong các lần đổi biểu phí trước, hai kênh có được sửa đồng thời không? | Xem lịch sử thay đổi, issue và review; đối chiếu lý do sửa | Phân biệt trùng quy tắc thật với giống nhau tình cờ |
| Có test tại trọng lượng 2 kg và các mức sát biên không? | Xem hoặc bổ sung test của hợp đồng hiện hành | Bảo vệ điểm dễ đổi hành vi khi tái cấu trúc |
| Điều kiện miễn phí của hai kênh có chắc chắn khác nhau không? | Đối chiếu đặc tả và test các trường hợp mua hàng | Tránh vô tình áp chính sách bán lẻ sang bán sỉ |
| Việc gom công thức có làm API và dependency phức tạp hơn không? | Thử thiết kế thay thế trên một diff nhỏ, review coupling | Tránh abstraction tổng quát hơn mức cần thiết |

### Bước C: Test để ghi nhận hành vi hiện tại

Trước khi thay đổi, ta cần ít nhất các trường hợp sau. Giá trị bên dưới là kỳ vọng suy ra từ **đoạn mã minh họa**, không phải đặc tả của một hệ thống thực tế.

| Đầu vào | Kênh | Kết quả hiện tại |
| --- | --- | --- |
| 2 kg, đơn 499.999đ, không có hợp đồng miễn phí | Bán lẻ | 30.000đ |
| 2 kg, đơn 500.000đ, không có hợp đồng miễn phí | Bán lẻ | 0đ |
| Trên 2 kg, đơn 499.999đ, không có hợp đồng miễn phí | Bán lẻ | 50.000đ |
| Trên 2 kg, đơn 500.000đ, có hợp đồng miễn phí | Bán sỉ | 0đ |
| Trên 2 kg, đơn 500.000đ, không có hợp đồng miễn phí | Bán sỉ | 50.000đ |

Để thực thi test tự động, hai hàm cần được export hoặc kiểm tra qua API công khai đang gọi chúng. Có thể bổ sung test cho trọng lượng 0, số âm, NaN hoặc dữ liệu thiếu **theo hợp đồng đầu vào thực tế**: không tự coi việc thay đổi cách xử lý các đầu vào này là refactoring nếu trước đó chúng có thể được người dùng quan sát.

### Bước D: Chọn mức thay đổi tương xứng với bằng chứng

Giả sử chủ sở hữu xác nhận *cả hai kênh thực sự dùng cùng bảng phí cơ bản*, thường thay đổi đồng thời, còn quy tắc miễn phí là riêng. Một phương án nhỏ là chỉ tách **phí cơ bản**:

~~~ts
type Order = {
  weightKg: number;
  totalVnd: number;
  hasFreeShippingContract: boolean;
};

function baseShippingFee(weightKg: number): number {
  return weightKg <= 2 ? 30_000 : 50_000;
}

function retailShippingFee(order: Order): number {
  const baseFee = baseShippingFee(order.weightKg);
  return order.totalVnd >= 500_000 ? 0 : baseFee;
}

function wholesaleShippingFee(order: Order): number {
  const baseFee = baseShippingFee(order.weightKg);
  return order.hasFreeShippingContract ? 0 : baseFee;
}
~~~

Hợp đồng đầu ra của hai hàm được giữ nguyên theo các trường hợp đang hỗ trợ; điều kiện miễn phí vẫn riêng biệt. Nếu phát hiện hai kênh chuẩn bị có hai biểu phí độc lập, quyết định đúng có thể là **chưa gom**, ghi rõ lý do và bổ sung test cho mỗi chính sách. Cả hai quyết định đều có thể có cơ sở; điều quan trọng là chúng dựa trên kết quả chẩn đoán, không dựa vào sở thích viết mã.

**Chi tiết kỹ thuật cần chú ý:** bản sau vẫn tính phí cơ bản trước khi kiểm tra miễn phí, giống bản đầu. Nếu chuyển phép tính vào riêng nhánh phải trả phí, việc đọc thuộc tính trọng lượng có thể xảy ra với số lần hoặc thứ tự khác trong một số kiểu đối tượng có getter. Ở mã thật cần giữ nguyên thứ tự thực thi và các tác dụng phụ quan sát được; không được giả định mọi phép trích xuất đều an toàn chỉ vì giá trị trả về trong vài test vẫn trùng khớp.

## 5. Quy trình chẩn đoán thực hành

Một quy trình nhỏ, lặp lại được, giúp tránh hai cực đoan: sửa hết mọi dấu hiệu hoặc bỏ qua mọi cảnh báo.

### 5.1. Xác định phạm vi và vấn đề thực tế

Ghi rõ module, chức năng, luồng sử dụng, người phụ trách và áp lực thay đổi. Một code smell có thể đáng ưu tiên khi nằm trong phần thường sửa và đã gây lỗi, nhưng ít cấp bách khi thuộc thành phần ổn định, đã cô lập và hiếm khi phải đụng đến.

Đừng chỉ đọc một phương thức riêng lẻ: hãy xem caller, các lớp/đối tượng mà nó dùng, giao dịch, biến trạng thái, ngoại lệ, test và hợp đồng đối với phía ngoài.

### 5.2. Chuyển quan sát thành giả thuyết và phản giả thuyết

Viết một mệnh đề có thể sai. Với Shotgun Surgery, có thể đặt:

> Mỗi lần thay đổi quy tắc xếp hạng khách hàng phải cập nhật nhiều dịch vụ vì quy tắc bị nhân bản. Nếu đúng, các thay đổi gần đây sẽ lặp lại cùng một biểu thức/ngưỡng và test dễ bị thiếu ở một dịch vụ.

Đồng thời đặt phương án thay thế:

> Các tệp được sửa thuộc các lớp API, miền nghiệp vụ và giao diện, nên việc sửa nhiều tệp là cần thiết để thực hiện một yêu cầu xuyên lớp; không có logic nghiệp vụ bị nhân bản.

Sự tồn tại của một lời giải thích khác giúp tránh **thiên kiến xác nhận**: chỉ tìm những dữ kiện củng cố ý nghĩ ban đầu.

### 5.3. Xác định bằng chứng trước khi thu thập

Chọn một số bằng chứng phù hợp với giả thuyết:

- **Cấu trúc mã:** các nhóm trách nhiệm, mức phụ thuộc, đường đi dữ liệu, nhánh điều kiện, chỗ khai báo và sử dụng trạng thái.
- **Lịch sử thay đổi:** cùng yêu cầu cần sửa những tệp nào, phần sửa có mang cùng ý nghĩa không, có lỗi do bỏ quên một nơi không.
- **Kiểm thử:** test nào bảo vệ đầu ra, ngoại lệ và tác dụng phụ; chỗ nào khó cô lập, phải mock quá nhiều hay thường xuyên hỏng bởi thay đổi không liên quan.
- **Bối cảnh nghiệp vụ:** ai sở hữu quy tắc, điều gì dự kiến thay đổi, hai đoạn giống nhau có thật sự phải tiến hóa cùng nhau không.
- **Chỉ số:** số vị trí cần sửa, độ phức tạp nhánh, mức coupling, độ trùng lặp, thời gian thay đổi và lỗi hồi quy.

Các số đo phải có **mốc so sánh và phạm vi**. Ví dụ “hàm có 18 nhánh” chưa nói lên rủi ro nếu đó là bộ phân tích một cú pháp vốn cần nhiều trường hợp. “Trong ba lần sửa quy tắc giá gần đây, mỗi lần có hai điểm bị bỏ sót dẫn đến hotfix” là bằng chứng trực tiếp hơn, nếu được xác nhận từ lịch sử lỗi.

### 5.4. Tìm cả bằng chứng phản chứng

Có thể đặt câu hỏi: *Điều gì khiến tôi giữ nguyên thiết kế?* Chẳng hạn, nếu đoạn mã trùng lặp là hai chính sách nghiệp vụ có chủ sở hữu và lịch thay đổi độc lập, giải pháp gom chung mất đi sức thuyết phục. Nếu một Large Class bảo vệ các bất biến giao dịch phải nhất quán, việc tách tùy tiện có thể tạo rủi ro lớn hơn.

Tránh lẫn **tương quan** với **nguyên nhân**. Hai tệp thường xuất hiện trong cùng commit không chứng minh chúng có coupling không cần thiết: một yêu cầu có thể chủ đích đổi cả contract API và giao diện. Cần đọc *vì sao* thay đổi xảy ra.

### 5.5. Quyết định và ghi lại lý do

Sau khi điều tra, có bốn hướng hợp lý:

| Quyết định | Khi nào phù hợp | Việc tiếp theo |
| --- | --- | --- |
| **Refactor có mục tiêu** | Bằng chứng cho thấy rủi ro thiết kế rõ ràng, lợi ích dự kiến lớn hơn chi phí và có đường kiểm chứng hành vi | Chọn kỹ thuật nhỏ nhất giải quyết nguyên nhân, viết/hoàn thiện test và đổi từng bước |
| **Bổ sung test hoặc quan sát** | Nghi ngờ hợp lý nhưng chưa rõ hành vi hiện tại hoặc thiếu dữ liệu | Đặt đường cơ sở trước khi sửa cấu trúc |
| **Theo dõi, trì hoãn có lý do** | Vấn đề có thật nhưng hiếm thay đổi, tác động thấp hoặc rủi ro sửa đang cao | Ghi điều kiện xem xét lại, chẳng hạn khi tính năng sắp được mở rộng |
| **Giữ nguyên** | Bằng chứng bác bỏ giả thuyết hoặc cấu trúc hiện tại phục vụ yêu cầu tốt | Ghi ngắn gọn vì sao smell không phải vấn đề trong ngữ cảnh này |

“Không refactor” sau khi đã kiểm chứng có thể là quyết định kỹ thuật tốt. Ngược lại, không có bug được báo cáo không đủ để kết luận không có vấn đề thiết kế: chi phí thay đổi và nguy cơ lỗi trong tương lai cũng quan trọng.

## 6. Dùng test và chỉ số đúng vai trò

### Test là căn cứ về hành vi, không phải máy chấm điểm thiết kế

Trước khi tái cấu trúc, cần mô tả đầu ra, lỗi, thay đổi trạng thái và tác dụng phụ của những luồng chịu ảnh hưởng. **Characterization test** có thể giúp ghi nhận hành vi hiện tại ở code legacy; **unit test** kiểm tra quy tắc riêng; **integration/contract test** kiểm tra tương tác với database, API hoặc message broker.

Bộ test xanh sau refactor cung cấp **bằng chứng giảm rủi ro**, không phải chứng minh tuyệt đối hai triển khai tương đương. Test có thể thiếu dữ liệu biên, thiếu trường hợp đồng thời hoặc vô tình dựa vào chi tiết nội bộ. Coverage cho biết phần mã được thực thi, không tự cho biết assertion có đúng hay bao phủ đủ hành vi quan trọng.

Khi quan sát thấy bug trong lúc chuẩn bị refactor, ghi rõ hành vi hiện tại và mong đợi mới. Một thay đổi sửa bug nên có test và mục tiêu riêng, bởi **refactoring theo nghĩa chặt chẽ phải giữ nguyên hành vi quan sát được theo hợp đồng hiện hành**.

### Chỉ số là phép đo hỗ trợ lập luận

| Chỉ số | Hỗ trợ trả lời câu hỏi | Cảnh giác |
| --- | --- | --- |
| Số dòng và độ phức tạp nhánh | Có vùng nào nhiều đường đi cần hiểu/kiểm thử? | Dài hoặc nhiều nhánh không mặc nhiên là sai; không tự áp ngưỡng cứng |
| Coupling/dependency | Thành phần đang phụ thuộc vào những đối tượng nào? | Phụ thuộc có chủ đích tại ranh giới abstraction không nhất thiết là smell |
| Độ trùng lặp | Những khối tương đồng nằm ở đâu? | Trùng cú pháp không đồng nghĩa trùng quy tắc |
| Change coupling (cùng thay đổi) | Những tệp nào thường được sửa trong cùng yêu cầu? | Cần phân biệt sửa vì cùng lý do với sửa do yêu cầu xuyên lớp |
| Số nơi phải sửa cho một quy tắc | Tính lan truyền của một thay đổi có đang lớn? | Phải so những yêu cầu có độ phức tạp tương đương |
| Lỗi hồi quy, thời gian hoàn thành thay đổi | Rủi ro bảo trì có gây hậu quả đo được? | Bị ảnh hưởng bởi độ khó tính năng, kinh nghiệm nhóm và môi trường |

Không tối ưu vì “giảm được 40 dòng” hoặc “tăng 10% coverage” nếu chưa xác định mục tiêu cần cải thiện. Nên kiểm tra kết quả sau thay đổi bằng cùng loại công việc hoặc tình huống tương đương, và thừa nhận các yếu tố gây nhiễu.

## 7. Mẫu phiếu chẩn đoán ngắn

Trước khi mở một pull request refactoring, người thực hiện có thể điền phiếu sau. Đây là công cụ định hướng thảo luận, không phải một biểu mẫu hành chính bắt buộc:

~~~text
Vị trí / luồng:
Smell quan sát thấy:
Ảnh hưởng cụ thể đang nghi ngờ:

H1 - giả thuyết nguyên nhân:
H2 - giải thích thay thế:
Bằng chứng ủng hộ cần thu thập:
Bằng chứng nào sẽ bác bỏ H1:
Nguồn kiểm chứng (code, test, commit, nghiệp vụ, chỉ số):

Kết luận hiện tại (đủ/chưa đủ bằng chứng):
Quyết định (refactor / thêm test / theo dõi / giữ nguyên):
Nếu refactor, hành vi bắt buộc giữ nguyên:
Cách đo lợi ích và kiểm tra hồi quy:
~~~

**Ví dụ điền rút gọn:**

- **Dấu hiệu:** cùng công thức phí cơ bản theo trọng lượng xuất hiện ở hai luồng giao hàng.
- **H1:** hai luồng dùng chung một quy tắc cơ bản, sửa độc lập có nguy cơ lệch biểu phí.
- **H2:** hai biểu phí sẽ được quản lý riêng trong đợt sản phẩm tiếp theo.
- **Bằng chứng cần xác minh:** đặc tả từ người sở hữu hai kênh, commit thay đổi biểu phí, test ranh giới 2 kg.
- **Quyết định:** chỉ tách công thức cơ bản nếu có bằng chứng H1 đúng và không có ràng buộc độc lập cản trở; giữ nguyên điều kiện miễn phí riêng của từng kênh.
- **Bảo vệ hành vi:** test tại 2 kg, sát ngưỡng tổng đơn 500.000đ, hợp đồng miễn phí có/không.

Nếu phần **bằng chứng** chưa có, nên ghi “chưa xác minh” thay vì viết một kết luận nghe có vẻ chắc chắn.

## 8. Bài tập tình huống

### Tình huống 1: Long Method

Một phương thức 140 dòng xử lý tạo báo cáo gồm xác thực tham số, lấy dữ liệu, tổng hợp, định dạng và ghi tệp. Mỗi quý nhóm chỉ sửa phần định dạng, nhưng một vài test tổng hợp thường hỏng sau khi sửa.

**Câu hỏi:** Hãy nêu một giả thuyết, một giả thuyết thay thế, hai nguồn bằng chứng và một phương án refactoring nếu giả thuyết được ủng hộ.

**Gợi ý:** Có thể giả thuyết các phần định dạng và tổng hợp đang chia sẻ trạng thái trung gian không cần thiết, khiến sửa định dạng gây tác động đến phép tính. Giải thích thay thế là test tổng hợp đang kiểm tra cả định dạng đầu ra, nên thất bại đúng theo hợp đồng test. Cần đọc assertion, các caller, luồng dữ liệu và lịch sử thay đổi. Chỉ khi xác nhận trách nhiệm bị trộn, mới cân nhắc Extract Function để tách bước định dạng mà giữ nguyên kết quả, lỗi và thứ tự ghi tệp.

### Tình huống 2: Shotgun Surgery

Một yêu cầu đổi tên trường từ phía nghiệp vụ khiến nhóm phải sửa bảy tệp: DTO công khai, bộ ánh xạ, domain, repository, migration, API documentation và giao diện.

**Câu hỏi:** Số tệp bị sửa có đủ chứng minh Shotgun Surgery không? Cần thêm bằng chứng nào?

**Gợi ý:** Chưa đủ. Việc đổi tên xuyên tầng có thể yêu cầu sửa đúng các hợp đồng khác nhau. Cần kiểm tra liệu cùng một quy tắc chuyển đổi hoặc tên nghiệp vụ có bị nhân bản trái mục đích ở nhiều nơi, liệu có các sửa đổi bỏ sót gây lỗi hay không, và có cơ chế ánh xạ phù hợp để cô lập thay đổi không. Không nên gom các tầng khác trách nhiệm chỉ để làm giảm số tệp.

### Tình huống 3: Feature Envy

Một phương thức trong OrderService gọi nhiều trường của Customer để tính mức ưu đãi. Tuy nhiên, mức ưu đãi còn phụ thuộc chiến dịch, khu vực giao hàng và thời điểm.

**Câu hỏi:** Có nên Move Method sang Customer ngay không?

**Gợi ý:** Cần xác định ai sở hữu chính sách ưu đãi và dữ liệu nào là bất biến của Customer. Phương thức có thể đang điều phối nhiều chính sách và việc đưa tất cả vào Customer sẽ làm lớp này biết quá nhiều về khuyến mãi, giao hàng và thời gian. Có thể cân nhắc đối tượng chính sách chuyên trách hoặc giữ điều phối hiện tại, nhưng chỉ sau khi xác minh dependency, test và yêu cầu thay đổi tương lai.

## 9. Tự đánh giá trước khi quyết định sửa

Hãy tự trả lời năm câu hỏi: (1) Tôi đang nói về **dấu hiệu quan sát được** hay đã kết luận nguyên nhân? (2) Nếu giả thuyết của tôi sai, dữ liệu nào có thể cho thấy điều đó? (3) Quy tắc nghiệp vụ và trách nhiệm nào sẽ bị ảnh hưởng nếu tôi đổi thiết kế? (4) Test nào bảo vệ hành vi hiện tại, gồm cả tác dụng phụ và trường hợp biên? (5) Sau refactor, tôi sẽ đánh giá khả năng bảo trì tốt hơn bằng bằng chứng nào?

Khi chưa trả lời được, một bước điều tra nhỏ thường có giá trị hơn một thay đổi cấu trúc lớn.

## Ghi nhớ

- **Code smell là tín hiệu để điều tra, không phải mệnh lệnh refactor.** Cùng một dấu hiệu có thể mang ý nghĩa khác nhau trong các bối cảnh nghiệp vụ khác nhau.
- **Giả thuyết tốt phải cụ thể và có thể bị bác bỏ.** Luôn tìm giải thích thay thế và cả bằng chứng ngược với nhận định ban đầu.
- **Bằng chứng đến từ nhiều nguồn:** code, caller, lịch sử thay đổi, yêu cầu nghiệp vụ, test, chỉ số và kinh nghiệm vận hành; không dùng một số đo làm kết luận thay toàn bộ ngữ cảnh.
- **Chọn hành động theo rủi ro và lợi ích thật:** refactor khi có mục tiêu rõ, bổ sung test khi thiếu đường cơ sở, hoặc giữ nguyên khi giả thuyết không đứng vững.
- **Khi refactor, phải bảo toàn hành vi theo hợp đồng hiện tại** và kiểm chứng ở mức phù hợp. Cải thiện cấu trúc chỉ có ý nghĩa khi giúp việc hiểu, sửa và bảo trì phần mềm an toàn hơn.
