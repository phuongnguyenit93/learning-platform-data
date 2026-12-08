# Vì sao có dấu hiệu đáng nghi chưa đủ để kết luận phải sửa mã

Trong quá trình bảo trì phần mềm, lập trình viên có thể bắt gặp một phương thức dài hàng trăm dòng, một lớp có nhiều thuộc tính, hai đoạn mã tương tự nhau hoặc một thay đổi nhỏ phải đi qua nhiều file. Đây là những **dấu hiệu đáng nghi (code smell)**: chúng gợi ý rằng thiết kế *có thể* đang gây khó hiểu, khó thay đổi hoặc dễ phát sinh lỗi. Nhưng **nhận ra dấu hiệu không đồng nghĩa với chứng minh rằng phải refactor**.

Một code smell là **điểm bắt đầu của việc điều tra**, không phải bản án dành cho đoạn mã. Quyết định sửa cần dựa vào trách nhiệm của thành phần, ngữ cảnh nghiệp vụ, khả năng bảo trì thực tế, bằng chứng từ thay đổi và mức an toàn của việc sửa. Cách tư duy này giúp nhận diện đúng các dấu hiệu như **Long Method, Large Class, Duplicate Code, Feature Envy, Shotgun Surgery** mà không biến việc refactoring thành thao tác máy móc.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **dấu hiệu**, **vấn đề đã được kiểm chứng** và **quyết định refactor**.
- Giải thích vì sao cùng một biểu hiện trong mã có thể hợp lý ở ngữ cảnh này nhưng gây hại ở ngữ cảnh khác.
- Thu thập bằng chứng bằng lịch sử thay đổi, ranh giới trách nhiệm, kiểm thử và chỉ số phù hợp.
- Chọn thời điểm và kỹ thuật refactoring dựa trên rủi ro và lợi ích, kể cả trường hợp **chủ động giữ nguyên mã**.

## 1. Từ “trông đáng nghi” đến “đang gây hại” là một khoảng cách

Giả sử một phương thức có 150 dòng. Số dòng là điều **quan sát được**; kết luận “phương thức này có nhiều trách nhiệm” là một **giả thuyết**; nhận định “nó khiến sửa quy tắc tính phí dễ làm hỏng quy tắc xuất hóa đơn” chỉ đáng tin khi có **bằng chứng**. Việc “phải tách ngay thành năm phương thức” lại là một **quyết định can thiệp**, cần cân nhắc thêm lợi ích, chi phí và rủi ro.

| Mức độ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dấu hiệu** | Ta thấy điều gì trong mã? | Một phương thức dài, có nhiều nhánh và gọi nhiều dịch vụ. |
| **Giả thuyết** | Thiết kế có thể gặp vấn đề gì? | Phương thức trộn chính sách giá, xử lý thanh toán và gửi thông báo. |
| **Bằng chứng** | Điều gì cho thấy vấn đề thực sự xảy ra? | Ba lần sửa giá gần đây đều đụng đến luồng thanh toán; một lần gây lỗi hồi quy. |
| **Quyết định** | Sửa có giải quyết vấn đề đủ an toàn và đáng chi phí không? | Tách phần tính giá thành hàm thuần, bảo vệ thứ tự giao dịch bằng kiểm thử. |

Nếu nhảy thẳng từ dòng đầu sang dòng cuối, ta đang **tối ưu theo hình dạng mã** thay vì theo rủi ro bảo trì. Mã ngắn hơn, ít lớp hơn hay ít đoạn lặp hơn không tự động có nghĩa là thiết kế tốt hơn.

### Code smell khác lỗi chương trình như thế nào?

- **Bug** là hành vi sai so với yêu cầu, chẳng hạn số tiền hoàn không khớp hóa đơn. Bug cần được khắc phục vì đầu ra đang sai.
- **Code smell** là đặc điểm cấu trúc có khả năng làm việc hiểu, sửa, mở rộng hoặc kiểm thử khó hơn. Nó có thể tồn tại khi chương trình vẫn chạy đúng.
- **Refactoring** là thay đổi cấu trúc nội bộ với mục tiêu giữ nguyên hành vi quan sát được. Nếu đồng thời thay đổi quy tắc nghiệp vụ, đó là thay đổi hành vi và cần được xác nhận, kiểm thử riêng.

Smell không phải lý do để bỏ qua bug; ngược lại, một bug cũng chưa chứng minh toàn bộ thiết kế phải viết lại. Cần xác định nguyên nhân gây lỗi trước khi mở rộng phạm vi sửa.

## 2. Vì sao cùng một dấu hiệu có thể dẫn đến các quyết định khác nhau?

### 2.1. Ngữ cảnh quyết định trách nhiệm hợp lý

Một lớp có thể chứa nhiều thao tác vì nó thật sự đại diện cho một khái niệm nghiệp vụ thống nhất. Một bộ điều phối quy trình có thể gọi nhiều thành phần, trong khi chính sách của từng thành phần vẫn được đặt đúng chỗ. Ngược lại, một lớp chỉ có 80 dòng vẫn có thể sai trách nhiệm nếu vừa tính thuế vừa định dạng giao diện.

Do đó, cần đặt câu hỏi: **Những đoạn mã này thay đổi vì cùng một lý do hay vì các lý do độc lập?** Sự thống nhất về trách nhiệm và lý do thay đổi quan trọng hơn kích thước tuyệt đối.

### 2.2. Sự giống nhau trong cú pháp chưa chắc là cùng một quy tắc

Hai đoạn mã trùng nhau hôm nay có thể thuộc hai chính sách độc lập và sẽ thay đổi khác nhau vào ngày mai. Gộp chúng quá sớm tạo ra một điểm phụ thuộc chung; một thay đổi phục vụ chính sách A có thể bất ngờ ảnh hưởng chính sách B.

Ngược lại, nếu cả hai đều triển khai **một quy tắc dùng chung được xác nhận**, lặp mã lại khiến việc cập nhật quy tắc dễ thiếu sót. Cần phân biệt **trùng cách viết** với **trùng tri thức nghiệp vụ**.

### 2.3. Ràng buộc kỹ thuật và lịch sử thiết kế có thể có lý do

Một khối xử lý dài có thể được tạo tự động, phải tương thích với giao thức cũ, cần giữ thứ tự thao tác hoặc được tối ưu vì yêu cầu hiệu năng. Những lý do này không miễn trừ việc cải thiện mã, nhưng khiến chi phí và cách cải thiện khác nhau. Với mã sinh tự động, sửa tay phần được sinh ra thường là sai chỗ; nên xem nguồn tạo mã. Với quy trình có giao dịch, việc tách hàm không được vô tình thay đổi thời điểm lưu dữ liệu hoặc xử lý lỗi.

### 2.4. Dấu hiệu không cho biết mức ưu tiên

Một đoạn mã xấu về hình thức nhưng ổn định nhiều năm, ít được thay đổi và có kiểm thử tốt có thể ít cấp bách hơn một đoạn mã ngắn nhưng mỗi tuần đều gây lỗi. Mức ưu tiên phụ thuộc vào **tác động đã thấy hoặc sắp xảy ra**: tần suất thay đổi, hậu quả khi sai, chi phí hiểu mã, khả năng kiểm thử và công việc sắp triển khai.

### 2.5. Refactoring cũng có chi phí và rủi ro

Ngay cả khi mục tiêu là giữ nguyên hành vi, sửa cấu trúc vẫn có thể làm thay đổi thứ tự gọi, xử lý ngoại lệ, thời điểm làm tròn số, giao dịch, hiệu năng hoặc hợp đồng công khai. Nếu không có phép đo hay kiểm thử bảo vệ hành vi quan trọng, lựa chọn đúng đôi khi là **xây dựng lưới an toàn trước**, rồi mới sửa cấu trúc.

## 3. Đọc năm code smell như những giả thuyết có thể kiểm chứng

| Dấu hiệu | Điều quan sát được | Vì sao chưa đủ để kết luận? | Bằng chứng nên tìm |
| --- | --- | --- | --- |
| **Long Method** | Một phương thức dài, nhiều bước hoặc nhánh. | Các bước có thể phục vụ một quy trình thống nhất, có thứ tự cần giữ. | Có nhiều lý do thay đổi độc lập không? Có khó viết test riêng cho chính sách bên trong không? Có lỗi do sửa nhầm bước không? |
| **Large Class** | Lớp lớn, nhiều trường/phương thức/phụ thuộc. | Kích thước chưa cho biết độ kết dính; lớp điều phối hoặc mã được sinh có đặc thù riêng. | Những nhóm phương thức có thay đổi cùng nhau không? Người sửa một chức năng có phải hiểu nhiều chức năng không liên quan không? |
| **Duplicate Code** | Các khối mã giống nhau hoặc rất giống nhau. | Giống cú pháp chưa chắc là cùng một chính sách hay cùng vòng đời thay đổi. | Các bản sao có luôn phải cập nhật đồng bộ không? Có bug do quên cập nhật một nơi không? Chủ sở hữu quy tắc có thực sự giống nhau không? |
| **Feature Envy** | Một phương thức liên tục đọc dữ liệu hoặc gọi hành vi của đối tượng khác. | Bộ chuyển đổi, trình bày hoặc điều phối có thể hợp lý khi tiêu thụ dữ liệu từ đối tượng đó. | Logic đó thuộc bất biến của đối tượng nào? Đặt ở đâu thì ít phụ thuộc và dễ kiểm thử hơn? |
| **Shotgun Surgery** | Một thay đổi yêu cầu sửa nhiều nơi. | Thay đổi xuyên các tầng giao diện–API–lưu trữ đôi khi là hệ quả tự nhiên của hợp đồng hệ thống. | Có cùng một quy tắc nghiệp vụ bị nhân bản ở nhiều nơi không? Những file nào thường đổi cùng nhau và vì sao? |

Các dấu hiệu có thể cùng xuất hiện. Ví dụ, một **Large Class** chứa nhiều **Long Method** và lặp chính sách giảm giá ở ba phương thức. Tuy nhiên, đếm được ba tên smell không chứng minh nên thực hiện ba lần refactor. Hãy tìm **nguyên nhân chung**: có phải một chính sách đang nằm ở nhiều nơi, hay đơn thuần là các thao tác cùng phục vụ một nghiệp vụ?

## 4. Tình huống 1: Duplicate Code nhưng chưa chắc nên gộp

Một hệ thống có hai kênh bán hàng, mỗi kênh đang thu phí 2% và làm tròn đến đơn vị tiền nhỏ nhất:

~~~typescript
function onlineChannelFee(amountInCents: number): number {
  return Math.round(amountInCents * 0.02);
}

function partnerChannelFee(amountInCents: number): number {
  return Math.round(amountInCents * 0.02);
}
~~~

Hai hàm giống hệt nhau. Một thao tác quen thuộc là gộp thành hàm **calculateFee** dùng chung. Nhưng hãy kiểm tra yêu cầu: phí trực tuyến do nhóm thương mại quyết định, còn phí đối tác nằm trong hợp đồng có ngày hiệu lực riêng. Cùng mức 2% hiện tại **không chứng minh hai chính sách là một**.

Nếu gộp hai chính sách vào một hàm rồi thêm nhiều nhánh theo kênh, mỗi thay đổi hợp đồng sẽ phải kiểm tra rủi ro ảnh hưởng kênh kia. Trong trường hợp này, việc giữ hai hàm độc lập có thể là quyết định có chủ đích.

Ngược lại, nếu cả hai hàm được tài liệu nghiệp vụ xác nhận đều dùng chung **biểu phí nền tảng** và lịch sử cho thấy mỗi lần đổi mức phí luôn phải sửa cả hai, trùng lặp đang chứa một quy tắc duy nhất ở hai nơi. Khi đó, việc rút ra một hàm dùng chung có cơ sở:

~~~typescript
function platformFee(amountInCents: number, rate: number): number {
  return Math.round(amountInCents * rate);
}

function onlineChannelFee(amountInCents: number): number {
  return platformFee(amountInCents, 0.02);
}

function partnerChannelFee(amountInCents: number): number {
  return platformFee(amountInCents, 0.02);
}
~~~

Ví dụ sau mới chỉ trích xuất **cơ chế tính toán**, còn mức phí của từng kênh vẫn được nêu độc lập. Nếu cả hai thật sự chia sẻ *cùng chính sách mức phí*, có thể tiến xa hơn bằng một nguồn cấu hình hoặc một đối tượng chính sách chung. Mức trừu tượng hóa nên phản ánh điều đã xác minh, không phản ánh sự giống nhau tình cờ.

**Bằng chứng cần kiểm tra trước khi quyết định:** tài liệu nguồn của biểu phí, lịch sử thay đổi của hai hàm, bug do bỏ sót cập nhật, kế hoạch thay đổi hợp đồng và các trường hợp kiểm thử làm tròn. Đặc biệt, đừng âm thầm thay đổi quy tắc làm tròn khi chỉ định sửa cấu trúc.

## 5. Tình huống 2: Feature Envy hay trách nhiệm của tầng trình bày?

Một hàm tạo hàng dữ liệu cho màn hình quản trị đọc nhiều thuộc tính của đối tượng đơn hàng:

~~~typescript
type Order = {
  id: string;
  customerName: string;
  itemCount: number;
  totalInCents: number;
};

function toAdminRow(order: Order): string[] {
  return [
    order.id,
    order.customerName,
    String(order.itemCount),
    (order.totalInCents / 100).toFixed(2)
  ];
}
~~~

Hàm này “quan tâm” nhiều dữ liệu của **Order**, nhưng trách nhiệm của nó là **chuyển dữ liệu sang định dạng màn hình quản trị**. Nếu chuyển **toAdminRow** vào **Order**, mô hình nghiệp vụ có thể bị ràng buộc với cách hiển thị của một màn hình cụ thể. Số lần truy cập thuộc tính vì thế chưa đủ để khẳng định có Feature Envy cần sửa.

Hãy so sánh với một hàm khác:

~~~typescript
function canCancel(order: Order & { status: string }): boolean {
  return order.status === "PENDING" && order.itemCount > 0;
}
~~~

Nếu quy tắc “đơn nào được hủy” là bất biến nghiệp vụ của **Order**, nó có thể phù hợp hơn ở một phương thức domain hoặc một chính sách chuyên trách. Lúc đó, di chuyển hành vi giúp gom quy tắc gần nơi sở hữu nó, nhất là khi nhiều luồng đang tự kiểm tra điều kiện hủy theo cách khác nhau.

**Câu hỏi phân biệt:** Hàm đang *định dạng/điều phối* dữ liệu hay đang *quyết định một quy tắc nghiệp vụ* của đối tượng? Trách nhiệm cần quyết định dựa trên lý do thay đổi, không dựa trên số dấu chấm trong biểu thức.

## 6. Tình huống 3: Thay đổi nhiều file có luôn là Shotgun Surgery?

Yêu cầu: “Thêm trường **mã vận đơn** vào trang chi tiết, API và tệp CSV xuất đơn.” Nhóm sửa model lưu trữ, bộ ánh xạ API, trang hiển thị và bộ xuất CSV. Một thay đổi chạm bốn nơi, nhưng mỗi nơi có một **trách nhiệm tích hợp riêng**. Chỉ từ số file bị sửa, chưa thể kết luận thiết kế có Shotgun Surgery.

Xét yêu cầu khác: “Đơn có tổng tiền từ một ngưỡng mới được miễn phí vận chuyển.” Nhóm phải sửa điều kiện ngưỡng trong bộ tính phí, API, giao diện và bộ tác vụ nền; trước đây đã có lỗi vì một nơi dùng ngưỡng cũ. Đây là bằng chứng mạnh hơn cho thấy **cùng một quy tắc nghiệp vụ đang bị phân tán**. Có thể gom chính sách miễn phí vận chuyển vào thành phần chuyên trách rồi để các tầng gọi hoặc sử dụng kết quả từ thành phần đó.

Điểm cần xem xét không phải “bao nhiêu file thay đổi”, mà là **vì sao chúng phải thay đổi cùng nhau**:

- Nhiều nơi chỉ khai báo hoặc biểu diễn một trường dữ liệu mới theo hợp đồng riêng: có thể là thay đổi xuyên tầng bình thường.
- Nhiều nơi cùng tự quyết định một điều kiện nghiệp vụ: khả năng cao có trùng lặp trách nhiệm.
- Nhiều nơi bị ràng buộc bởi cùng một phụ thuộc kỹ thuật: cần kiểm tra xem ranh giới hoặc giao diện có đang làm lan truyền thay đổi không.

## 7. Tình huống 4: Long Method và Large Class cần được đọc theo trách nhiệm

Giả sử phương thức **completeOrder** có các bước kiểm tra đơn, giữ hàng, thu tiền, lưu trạng thái và gửi thông báo. Phương thức có thể dài vì nó trình bày rõ **thứ tự của một luồng nghiệp vụ**. Nếu các quy tắc tính giá đã nằm ở dịch vụ riêng, các lời gọi chỉ làm nhiệm vụ điều phối và thứ tự xử lý dễ theo dõi, tách thêm lớp đôi khi chỉ buộc người đọc nhảy qua nhiều file.

Ngược lại, nếu ngay trong **completeOrder** có hàng chục nhánh tính thuế, kiểm tra ưu đãi và xử lý giao dịch, ba nhóm thay đổi khác nhau đều phải sửa cùng phương thức, thì Long Method đang gợi đúng vấn đề. Khi đó có thể **Extract Function** cho phép tính thuần, hoặc **Extract Class** cho chính sách chuyên biệt, nhưng phải bảo toàn thứ tự và xử lý lỗi của luồng giao dịch.

Tương tự, lớp **OrderService** dài 1.000 dòng chưa chắc sai chỉ vì dài. Hãy nhóm các phương thức theo lý do thay đổi:

| Quan sát cụ thể | Diễn giải đáng xem xét |
| --- | --- |
| Các phương thức chỉ điều phối cùng một vòng đời đơn hàng và ủy quyền nghiệp vụ. | Lớp có thể lớn nhưng vẫn tương đối kết dính; kiểm tra độ dễ đọc và khả năng kiểm thử trước. |
| Các phương thức quản lý đơn, tính thuế, xuất báo cáo và gửi email, với các nhóm sửa độc lập. | Có bằng chứng về nhiều trách nhiệm; cân nhắc tách lớp theo các ranh giới đã xác nhận. |
| Phần lớn lớp là mã sinh từ đặc tả giao thức. | Tìm điểm điều chỉnh ở đặc tả hoặc bộ sinh; tránh refactor trực tiếp file sẽ bị sinh lại. |

**Một câu hỏi hữu ích:** Khi yêu cầu nghiệp vụ A thay đổi, người bảo trì có buộc phải hiểu và động vào logic B không liên quan không? Nếu có, hãy tìm nguyên nhân về ranh giới trách nhiệm; nếu không, chỉ số kích thước chưa phải lý do đủ mạnh.

## 8. Thu thập bằng chứng: cần đo gì, và không nên tin chỉ số nào một cách tuyệt đối?

Chỉ số giúp ưu tiên kiểm tra, nhưng mỗi chỉ số đều có giới hạn. Không có ngưỡng số dòng, số phụ thuộc hay độ phức tạp nào áp dụng đúng cho mọi hệ thống.

| Nguồn bằng chứng | Cách dùng đúng | Giới hạn cần nhớ |
| --- | --- | --- |
| **Lịch sử commit, pull request** | Xem trong các thay đổi gần đây, một quy tắc buộc sửa ở bao nhiêu nơi và vì sao. | File thường đổi cùng nhau có thể đơn giản vì chúng cùng triển khai một tính năng xuyên tầng. |
| **Tần suất sửa và lỗi hồi quy** | Tìm vùng mã gây tốn nhiều lần sửa, làm chậm review hoặc thường gây lỗi. | Vùng có nhiều thay đổi có thể do sản phẩm đang phát triển nhanh, chưa chắc do cấu trúc xấu. |
| **Số dòng, độ phức tạp nhánh, độ sâu lồng nhau** | Xác định nơi cần đọc kỹ, nơi khó bao phủ bằng test. | Các chỉ số là tín hiệu về hình dạng; không tự đo được trách nhiệm hoặc đúng/sai nghiệp vụ. |
| **Mức phụ thuộc, fan-in/fan-out** | Đánh giá phạm vi tác động và ranh giới giữa các thành phần. | Thành phần điều phối hợp lệ cũng có thể có nhiều phụ thuộc. |
| **Độ khó kiểm thử** | Kiểm tra cần giả lập bao nhiêu phụ thuộc, có cô lập được quy tắc không. | Test khó có thể đến từ giao dịch hoặc tích hợp bên ngoài, không chỉ từ code smell. |
| **Thời gian hiểu mã và chi phí thay đổi** | Ghi nhận thời gian tìm đúng chỗ sửa, số vòng review, số lỗi sau sửa. | Cần so sánh các công việc tương đương; đánh giá chủ quan của một người là chưa đủ. |

Ví dụ, một công cụ báo phương thức có độ phức tạp cao. Thay vì đặt quy tắc “vượt ngưỡng là phải tách”, hãy mở các nhánh để xác định: chúng là những điều kiện của *một* máy trạng thái cần đọc cùng nhau, hay các chính sách độc lập đang bị nhét vào cùng nơi? Sau đó xem kiểm thử và lịch sử sửa đổi có củng cố giả thuyết nào.

Với số liệu trước–sau, ưu tiên các kết quả gắn với mục tiêu thực tế: số vị trí phải sửa cho một chính sách, số test cần dựng phức tạp, số lỗi hồi quy, thời gian thêm một trường hợp nghiệp vụ. Giảm dòng code chỉ là hệ quả phụ có thể có.

## 9. Quy trình quyết định trước khi refactoring

### Bước 1 — Mô tả dấu hiệu một cách trung tính

Ghi điều có thể kiểm tra được: “Có bốn nơi cùng kiểm tra ngưỡng miễn phí vận chuyển” hoặc “ba yêu cầu gần nhất đều sửa một phương thức xử lý đơn”. Tránh ghi kết luận trước như “thiết kế tệ” hoặc “chắc chắn phải tách”.

### Bước 2 — Đặt giả thuyết về tác hại

Nói rõ **điều gì trở nên khó khăn và với ai**: “Thay ngưỡng dễ quên cập nhật tác vụ nền, gây lệch số tiền trên API và hóa đơn”. Một giả thuyết tốt có thể bị bác bỏ bằng bằng chứng; chẳng hạn nếu bốn nơi chỉ *đọc một giá trị nguồn chung*, vấn đề nhân bản chính sách có thể không tồn tại.

### Bước 3 — Kiểm tra ngữ cảnh và lịch sử

Đối chiếu yêu cầu nghiệp vụ, người sở hữu chính sách, kế hoạch thay đổi, các lỗi đã xảy ra và một vài thay đổi đại diện. Xác định các thành phần có thật sự cần thay đổi cùng nhau hay chỉ trùng hình thức. Nếu thông tin chưa đủ, ghi nhận “chưa kết luận” là một kết quả hợp lệ.

### Bước 4 — Thiết lập lưới an toàn cho hành vi

Trước khi đổi cấu trúc, cần biết những gì **phải giữ nguyên**:

- **Unit test** cho quy tắc thuần: ngưỡng, biên, làm tròn, điều kiện phủ định.
- **Characterization test** để ghi nhận hành vi hiện hữu khi mã cũ thiếu đặc tả đáng tin, đồng thời kiểm tra hành vi đó có đúng yêu cầu hay không.
- **Integration/contract test** cho API, dữ liệu, giao dịch, sự kiện và kết nối ngoài nếu thay đổi có thể tác động tới chúng.
- **Đo hiệu năng** với dữ liệu đại diện nếu đường xử lý nhạy cảm về thời gian hoặc tài nguyên.

Test xanh chỉ chứng minh các tình huống *đã được kiểm tra* vẫn hoạt động; nó không thay thế việc đọc hợp đồng nghiệp vụ hay kiểm tra ảnh hưởng khi triển khai.

### Bước 5 — Chọn thay đổi nhỏ nhất giải quyết đúng nguyên nhân

| Vấn đề đã xác nhận | Kỹ thuật có thể cân nhắc | Điều phải giữ lại |
| --- | --- | --- |
| Một phương thức trộn tính toán độc lập với điều phối. | **Extract Function**, tách hàm thuần, hoặc **Extract Class** cho chính sách. | Hành vi, thứ tự gọi và xử lý lỗi của luồng chính. |
| Một lớp chứa các nhóm trách nhiệm thay đổi độc lập. | **Extract Class**, **Move Method** theo quyền sở hữu hành vi. | Ranh giới dữ liệu, bất biến và hợp đồng public. |
| Cùng một chính sách bị nhân bản ở nhiều nơi. | **Extract Function**, đối tượng chính sách hoặc một nguồn cấu hình chung. | Ý nghĩa từng chính sách; tránh gộp các quy tắc chỉ tình cờ giống nhau. |
| Quy tắc nghiệp vụ nằm xa dữ liệu và hành vi nó quản lý. | **Move Method** hoặc đặt quy tắc trong domain service phù hợp. | Hướng phụ thuộc giữa các tầng và khả năng kiểm thử. |
| Thay một quy tắc phải sửa ở nhiều thành phần không liên quan. | Gom chính sách, **Encapsulate** điểm thay đổi hoặc cải thiện giao diện. | Hợp đồng của các thành phần tiêu thụ và tính tương thích. |

Tên kỹ thuật không quyết định thiết kế. Ví dụ, **Move Method** chỉ tốt khi trách nhiệm chuyển đến nơi có quyền sở hữu phù hợp; di chuyển để giảm số lượt truy cập thuộc tính có thể làm tăng phụ thuộc sai tầng.

### Bước 6 — So sánh trước–sau và dừng đúng lúc

Sau mỗi bước nhỏ, chạy những phép kiểm tra liên quan và xem mục tiêu có cải thiện không: quy tắc có chỉ còn một nguồn sự thật không, đường đi thay đổi có gọn hơn không, test có rõ ràng hơn không, có thêm vòng phụ thuộc hoặc nhánh cấu hình mới không? Nếu bản sửa chỉ tạo thêm lớp chuyển tiếp mà không giảm rủi ro, cần xem lại hướng tiếp cận.

Trong một pull request có sửa nghiệp vụ, refactor quá rộng dễ làm việc review khó hơn. Có thể tách refactor có lưới an toàn thành một thay đổi riêng, rồi thực hiện tính năng trên cấu trúc đã được kiểm chứng.

## 10. Khi nào nên sửa ngay, khi nào nên theo dõi?

Hai trục hữu ích là **mức tác động lên công việc/hệ thống** và **độ tin cậy của bằng chứng về nguyên nhân**:

|  | Bằng chứng mạnh | Bằng chứng còn yếu |
| --- | --- | --- |
| **Tác động cao** | Ưu tiên refactor có kiểm thử bảo vệ, nhắm vào nguyên nhân đã biết. | Điều tra và bổ sung phép đo/test trước khi đổi kiến trúc lớn. |
| **Tác động thấp** | Sửa nhỏ khi đang chạm đúng vùng mã và lợi ích vượt chi phí; hoặc đưa vào backlog. | Giữ nguyên, ghi giả thuyết nếu hữu ích và quan sát thêm. |

**Tác động cao** có thể là lỗi lặp lại, thay đổi bắt buộc sắp tới, vùng mã nhạy cảm về tiền và dữ liệu, hoặc chi phí sửa tăng rõ rệt. **Bằng chứng mạnh** có thể là lịch sử nhiều lần sửa cùng quy tắc, trường hợp lỗi tái hiện được và ranh giới trách nhiệm được xác nhận bởi nghiệp vụ.

Giữ nguyên mã sau khi phân tích **không đồng nghĩa bỏ mặc chất lượng**. Đó có thể là quyết định kỹ thuật hợp lý nếu có lý do, phạm vi và điều kiện xem xét lại. Ví dụ: “Hai chính sách phí đang trùng công thức nhưng do hai hợp đồng khác nhau; giữ riêng và xem xét lại khi có xác nhận về biểu phí dùng chung”.

## 11. Mẫu ghi nhận quyết định ngắn cho nhóm

Khi một code smell gây tranh luận, một ghi chú nhỏ trong issue hoặc pull request giúp tránh nhận xét cảm tính:

> **Dấu hiệu:** Hai luồng bán hàng lặp công thức phí 2%.  
> **Giả thuyết:** Có thể đã nhân bản một quy tắc chung.  
> **Bằng chứng:** Hai hợp đồng quy định quyền thay đổi và ngày hiệu lực khác nhau; chưa ghi nhận lỗi do cập nhật thiếu.  
> **Quyết định:** Giữ chính sách riêng; chỉ cân nhắc trích xuất cơ chế làm tròn dùng chung sau khi có test biên.  
> **Xem xét lại khi:** Nghiệp vụ xác nhận hai luồng dùng chung một chính sách hoặc xuất hiện lỗi cập nhật lệch.

Một ghi chú tương tự có thể dẫn đến quyết định refactor ngay nếu bằng chứng ngược lại: cùng một điều kiện bị sao chép ở năm nơi, đã có lỗi lệch dữ liệu, và test hợp đồng đủ để bảo vệ thay đổi.

## 12. Tự kiểm tra qua ba tình huống

**Tình huống A:** Một hàm parser dài 220 dòng, chạy ổn định, có test bao phủ các định dạng đầu vào, hiếm khi thay đổi. Công cụ phân tích gắn cờ Long Method. Có đủ lý do chia hàm ngay không?

**Hướng phân tích:** Chưa đủ. Hãy xem độ dài đến từ một thuật toán thống nhất hay các trách nhiệm độc lập, có khó thêm định dạng mới hoặc xử lý lỗi không. Nếu không có tác hại đáng kể và việc tách tăng rủi ro, có thể giữ nguyên và giám sát.

**Tình huống B:** Quy tắc miễn phí vận chuyển được sao chép trong API, tác vụ nền và bộ tính phí. Một lần đổi ngưỡng đã khiến hai nơi trả kết quả khác nhau. Nên làm gì?

**Hướng phân tích:** Có bằng chứng về trùng chính sách và lỗi hồi quy. Xác định chủ sở hữu quy tắc, thêm test cho biên ngưỡng và các đường tích hợp, rồi đưa phép quyết định về một nơi có thể dùng chung. Kiểm chứng cả ba luồng trước–sau.

**Tình huống C:** Một trang báo cáo truy cập nhiều thuộc tính đơn hàng để tạo biểu đồ. Người review yêu cầu chuyển logic vào lớp **Order** vì “Feature Envy”. Có hợp lý không?

**Hướng phân tích:** Chưa chắc. Phần ánh xạ phục vụ giao diện có thể thuộc tầng trình bày. Chỉ phần tính toán là quy tắc nghiệp vụ của đơn hàng, nếu có, mới cần xem xét chuyển về đối tượng hoặc domain service phù hợp.

## Kết luận

Code smell hữu ích vì nó chỉ ra **nơi nên đặt câu hỏi**, không vì nó cho sẵn lệnh sửa. Trình tự đáng tin cậy là **quan sát dấu hiệu → nêu giả thuyết → kiểm tra ngữ cảnh và bằng chứng → cân nhắc tác động và rủi ro → refactor có kiểm thử khi cần**. Đôi khi kết quả đúng là tách phương thức, gom chính sách hoặc di chuyển hành vi; đôi khi là giữ nguyên mã với lý do rõ ràng. Chất lượng thiết kế được đánh giá qua khả năng thay đổi đúng và an toàn trong bối cảnh thực tế, không qua việc loại bỏ càng nhiều tên code smell càng tốt.
