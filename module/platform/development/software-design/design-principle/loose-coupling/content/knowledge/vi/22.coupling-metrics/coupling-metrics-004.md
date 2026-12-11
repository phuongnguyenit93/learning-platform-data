# Quan sát lịch sử các tệp hoặc mô-đun thay đổi cùng nhau

Một dấu hiệu cho thấy hai phần của hệ thống có thể đang phụ thuộc vào nhau là chúng thường xuyên phải được sửa trong cùng một lần thay đổi. Ví dụ, mỗi khi quy tắc tính phí vận chuyển thay đổi, nhóm phát triển cũng phải sửa bộ định dạng hóa đơn và API đơn hàng. Nếu ba phần nằm ở các module khác nhau nhưng thường xuyên xuất hiện trong cùng commit, lịch sử phát triển đang cung cấp một tín hiệu về sự phụ thuộc giữa chúng.

Hiện tượng này được gọi là **đồng thay đổi** (*co-change* hoặc *change coupling*). Phân tích đồng thay đổi xem xét lịch sử phiên bản để tìm các tệp hoặc mô-đun thường được sửa cùng nhau. Đây là một cách quan sát liên kết dựa trên hành vi thay đổi thực tế, bổ sung cho việc đọc sơ đồ phụ thuộc tĩnh hoặc đo số lượng import.

Trong thiết kế liên kết lỏng, các module nên có ranh giới giúp thay đổi một trách nhiệm mà không buộc nhiều phần không liên quan phải sửa theo. Lịch sử đồng thay đổi có thể giúp phát hiện những ranh giới đang không phản ánh đúng cách hệ thống thay đổi. Tuy nhiên, đồng thay đổi là tín hiệu cần điều tra, không phải bằng chứng tự động rằng thiết kế sai. Một tính năng mới có thể hợp lý khi chạm nhiều module; test và mã nguồn cũng thường thay đổi cùng nhau.

Bài học này trình bày cách thu thập lịch sử Git, xác định cặp tệp thay đổi cùng nhau, tính các chỉ số cơ bản, xây dựng bản đồ co-change ở cấp module và sử dụng kết quả để đặt câu hỏi kiến trúc.

## 1. Đồng thay đổi đo điều gì?

Giả sử một repository có ba tệp:

- `OrderService.java` xử lý quy trình đơn hàng.
- `ShippingPolicy.java` tính phí giao hàng.
- `InvoiceFormatter.java` tạo nội dung hóa đơn.

Trong một khoảng thời gian, nhóm phát triển thực hiện các commit sau:

| Commit | OrderService | ShippingPolicy | InvoiceFormatter |
|---|---:|---:|---:|
| C1 | Có | Có | Không |
| C2 | Có | Không | Có |
| C3 | Có | Có | Có |
| C4 | Không | Có | Không |
| C5 | Có | Có | Có |
| C6 | Không | Không | Có |

Từ lịch sử này, có thể quan sát:

- `OrderService.java` và `ShippingPolicy.java` cùng thay đổi trong C1, C3 và C5.
- `OrderService.java` và `InvoiceFormatter.java` cùng thay đổi trong C2, C3 và C5.
- `ShippingPolicy.java` và `InvoiceFormatter.java` cùng thay đổi trong C3 và C5.

Mỗi cặp có một số lần đồng thay đổi. Số lần càng lớn có thể cho thấy hai tệp thường cùng tham gia vào một thay đổi. Nhưng chỉ nhìn số đếm tuyệt đối chưa đủ: một tệp rất phổ biến trong lịch sử có thể đồng xuất hiện với nhiều tệp khác chỉ vì nó được sửa thường xuyên.

Cần xem xét đồng thời tần suất từng tệp, số commit chung, quy mô commit, khoảng thời gian và ngữ cảnh của thay đổi.

## 2. Thu thập lịch sử thay đổi từ Git

Git lưu lại commit và danh sách đường dẫn được thay đổi. Có thể bắt đầu bằng việc xem các tệp trong một khoảng thời gian:

~~~bash
git log --since="12 months ago" --no-merges --name-status --find-renames
~~~

Các tùy chọn có ý nghĩa:

- `--since` giới hạn khoảng thời gian phân tích.
- `--no-merges` bỏ commit merge để tránh đếm lại thay đổi đã có trong lịch sử nhánh, tùy quy trình merge của repository.
- `--name-status` hiển thị trạng thái thay đổi như thêm, sửa, xóa hoặc đổi tên.
- `--find-renames` giúp nhận diện một tệp được đổi tên thay vì coi nó như một tệp hoàn toàn mới.

Để khảo sát nhanh một nhóm mã nguồn:

~~~bash
git log --since="12 months ago" --no-merges --name-only --pretty=format:"COMMIT %H" -- "*.java"
~~~

Kết quả có dạng:

~~~text
COMMIT a1b2c3
src/order/OrderService.java
src/shipping/ShippingPolicy.java

COMMIT d4e5f6
src/order/OrderService.java
src/invoice/InvoiceFormatter.java
~~~

Đây là dữ liệu đầu vào để tạo tập tệp duy nhất trong từng commit. Một commit sửa cùng một tệp qua nhiều thao tác vẫn chỉ nên tính tệp đó một lần khi tính cặp đồng thay đổi.

Với repository lớn, nên dùng công cụ phân tích hoặc script đọc output Git theo cấu trúc rõ ràng. Tránh phân tích bằng cách đếm số dòng tên tệp trong output đã định dạng mà không tách commit, vì như vậy sẽ mất thông tin về nhóm tệp được thay đổi cùng nhau.

### Chọn khoảng thời gian có ý nghĩa

Một cửa sổ 6 đến 12 tháng có thể hữu ích cho sản phẩm phát triển liên tục, nhưng không phải lựa chọn mặc định cho mọi repository. Hãy chọn khoảng thời gian đủ bao phủ các chu kỳ phát triển và release liên quan.

- Repository mới có thể cần toàn bộ lịch sử.
- Sản phẩm có mùa vụ hoặc chu kỳ release dài cần cửa sổ dài hơn.
- Một đợt tái cấu trúc lớn có thể khiến lịch sử trước và sau thay đổi không còn so sánh trực tiếp.
- Một module vừa được viết lại có thể cần được phân tích riêng.

Nên ghi lại ngày bắt đầu, ngày kết thúc, nhánh được phân tích và bộ lọc đã dùng để kết quả có thể tái lập.

## 3. Chuẩn hóa dữ liệu trước khi tính

Một commit không phải lúc nào cũng tương ứng với một thay đổi kiến trúc độc lập. Commit có thể là sửa lỗi nhỏ, format toàn bộ repository, nâng dependency, đổi tên thư mục hoặc merge một nhánh lớn.

Trước khi tính co-change, hãy xác định đơn vị quan sát và lọc dữ liệu phù hợp.

### Những tệp thường cần xem xét riêng

- Tệp sinh tự động như mã generated, schema output hoặc client stub.
- Tệp lock dependency thay đổi khi nâng thư viện.
- Tệp format, lint hoặc cấu hình áp dụng toàn repository.
- Snapshot, fixture hoặc dữ liệu kiểm thử sinh tự động.
- Tệp tài liệu được cập nhật hàng loạt.
- Tệp cấu hình chung được nhiều module sử dụng.

Không nên xóa tất cả các nhóm này theo một quy tắc máy móc. Một file cấu hình chung có thể là nơi tập trung thay đổi thực sự; một migration file có thể phản ánh phụ thuộc dữ liệu quan trọng. Hãy phân loại theo mục tiêu phân tích và giữ lại một bản thống kê riêng nếu cần.

### Xử lý commit quá lớn

Một commit thay đổi hàng trăm tệp có thể tạo ra số lượng cặp rất lớn. Những cặp này không nhất thiết có quan hệ chặt; chúng có thể chỉ cùng nằm trong một đợt format hoặc đổi package.

Có thể:

- Đặt ngưỡng số tệp tối đa trong một commit để phân tích chính.
- Gắn nhãn các commit lớn và xem riêng.
- Tách commit refactor diện rộng khỏi commit thay đổi tính năng.
- So sánh kết quả trước và sau khi loại các commit ngoại lệ.

Không nên bỏ qua mọi commit lớn mà không ghi nhận. Một thay đổi diện rộng có thể phản ánh chính xác chi phí của một ranh giới kiến trúc khó thay đổi.

### Xử lý đổi tên và di chuyển tệp

Nếu đổi tên không được nhận diện, lịch sử của một tệp sẽ bị chia thành hai danh tính. Dùng khả năng rename detection của Git và, khi cần, chuẩn hóa đường dẫn sang danh tính logic ổn định hơn. Khi một tệp bị tách thành nhiều tệp hoặc nhiều tệp được hợp nhất, cần ghi nhận mốc tái cấu trúc để tránh diễn giải nhầm chuỗi lịch sử.

## 4. Tính số lần hai tệp thay đổi cùng nhau

Gọi:

- `N` là tổng số commit hợp lệ trong cửa sổ phân tích.
- `n(A)` là số commit có thay đổi tệp A.
- `n(B)` là số commit có thay đổi tệp B.
- `n(A,B)` là số commit có cả A và B.

Số lần đồng thay đổi của cặp A và B chính là `n(A,B)`. Có thể dùng số đếm này để sắp xếp các cặp xuất hiện thường xuyên nhất.

Tuy nhiên, số đếm tuyệt đối thiên về những tệp rất hoạt động. Nếu một tệp được sửa trong 80 commit, nó có nhiều cơ hội đồng xuất hiện với tệp khác hơn một tệp chỉ được sửa 5 lần.

Do đó, cần thêm các chỉ số chuẩn hóa.

## 5. Dùng xác suất có điều kiện để xem mức độ đi cùng

Một chỉ số đơn giản là xác suất quan sát B thay đổi khi A thay đổi:

\[
P(B \mid A) = \frac{n(A,B)}{n(A)}
\]

Tương tự:

\[
P(A \mid B) = \frac{n(A,B)}{n(B)}
\]

Hai giá trị có thể khác nhau vì tần suất thay đổi của A và B khác nhau.

Ví dụ:

- A xuất hiện trong 20 commit.
- B xuất hiện trong 12 commit.
- Cả A và B cùng xuất hiện trong 8 commit.

Khi đó:

\[
P(B \mid A) = \frac{8}{20} = 40\%
\]

\[
P(A \mid B) = \frac{8}{12} \approx 66.7\%
\]

Diễn giải: trong lịch sử đã chọn, 40% commit sửa A cũng sửa B; khoảng 66,7% commit sửa B cũng sửa A. Đây là mô tả lịch sử quan sát, không phải dự báo chắc chắn rằng lần sửa tiếp theo sẽ chạm tệp còn lại.

Xác suất có điều kiện hữu ích để phát hiện một tệp thường đi kèm một tệp khác, nhưng có thể bị ảnh hưởng khi một tệp là điểm nóng được sửa rất thường xuyên.

## 6. Dùng Jaccard để so sánh cặp tệp

Hệ số Jaccard so sánh số commit chung với tổng số commit có ít nhất một trong hai tệp:

\[
J(A,B) =
\frac{n(A,B)}
{n(A) + n(B) - n(A,B)}
\]

Với ví dụ trên:

\[
J(A,B) = \frac{8}{20+12-8} = \frac{8}{24} \approx 33.3\%
\]

Jaccard có giá trị từ 0 đến 1:

- 0: không có commit chung.
- Gần 1: phần lớn commit thay đổi một trong hai tệp cũng thay đổi tệp còn lại.
- 1: hai tệp xuất hiện trong chính xác cùng tập commit trong cửa sổ quan sát.

Jaccard giúp so sánh các cặp có tần suất hoạt động khác nhau. Tuy nhiên, nó không nói nguyên nhân vì sao hai tệp thay đổi cùng nhau, và giá trị cao có thể đến từ hai tệp luôn được cập nhật theo một quy trình release chung.

## 7. So sánh với mức nền bằng lift

Nếu B vốn đã xuất hiện trong nhiều commit, việc A và B cùng xuất hiện có thể không phải tín hiệu đặc biệt. Có thể so sánh xác suất có điều kiện với tần suất nền của B:

\[
Lift(A \rightarrow B) =
\frac{P(B \mid A)}{P(B)}
\]

Trong đó:

\[
P(B) = \frac{n(B)}{N}
\]

Giả sử có 120 commit hợp lệ, B xuất hiện trong 12 commit, A xuất hiện trong 20 commit và cặp A/B cùng xuất hiện 8 lần:

\[
P(B) = \frac{12}{120} = 10\%
\]

\[
Lift(A \rightarrow B) = \frac{40\%}{10\%} = 4
\]

Trong cửa sổ này, B xuất hiện cùng A thường xuyên gấp bốn lần tần suất nền của B. Lift cao là một tín hiệu đáng xem xét, nhưng nếu số lần quan sát rất ít thì kết luận có thể không ổn định. Luôn xem lift cùng với số lần đồng thay đổi tối thiểu và khoảng thời gian quan sát.

Không có một ngưỡng lift hay Jaccard đúng cho mọi dự án. Ngưỡng cần được hiệu chỉnh theo quy mô repository, mật độ commit và mục tiêu điều tra.

## 8. Từ cặp tệp đến bản đồ đồng thay đổi

Khi đã có các cặp tệp và trọng số, có thể biểu diễn kết quả thành đồ thị:

- Mỗi node là một tệp hoặc một module.
- Mỗi edge nối hai node có đủ số lần đồng thay đổi.
- Trọng số edge là số lần chung, Jaccard, lift hoặc kết hợp các chỉ số.
- Có thể lọc edge theo số lần quan sát tối thiểu để tránh nhiễu.

~~~mermaid
flowchart LR
    A[Order module]
    B[Shipping module]
    C[Invoice module]
    D[Identity module]

    A ---|co-change cao| B
    A ---|co-change vừa| C
    B ---|co-change vừa| C
~~~

Đồ thị giúp nhìn thấy cụm module thường thay đổi cùng nhau. Nếu hai module nằm xa nhau trong kiến trúc nhưng có edge mạnh và kéo dài qua nhiều giai đoạn, hãy kiểm tra xem chúng có đang chia sẻ một quy tắc hoặc một quyết định thay đổi chưa được mô hình hóa đúng chỗ hay không.

Có thể xây dựng đồ thị ở hai cấp:

1. **File-level:** phát hiện các cặp class, test, config hoặc schema thường đi cùng.
2. **Module-level:** gom đường dẫn vào module rồi tính số commit có thay đổi ở cả hai module.

Ở cấp module, một commit có nhiều tệp trong cùng module chỉ tính module đó một lần. Nếu không khử trùng lặp, module lớn sẽ có trọng số cao chỉ vì có nhiều file.

## 9. Tính đồng thay đổi ở cấp module

Giả sử repository có cấu trúc:

~~~text
src/
  orders/
  shipping/
  billing/
  identity/
~~~

Một commit thay đổi ba tệp trong orders và một tệp trong shipping được tính là một lần commit đồng thay đổi giữa module orders và shipping, không phải ba lần.

Với mỗi commit, hãy tạo tập module duy nhất:

~~~text
Commit C1:
  changed files:
    orders/OrderService.java
    orders/OrderPolicy.java
    shipping/ShippingPolicy.java

  changed modules:
    orders
    shipping
~~~

Sau đó tạo các cặp module không thứ tự từ tập đó. Cặp (orders, shipping) chỉ tăng một lần cho commit C1.

Có thể dùng bảng kết quả như sau:

| Module A | Module B | Commit A | Commit B | Commit chung | Jaccard |
|---|---|---:|---:|---:|---:|
| orders | shipping | 24 | 18 | 12 | 40% |
| orders | billing | 24 | 10 | 4 | 13.3% |
| identity | orders | 8 | 24 | 2 | 6.7% |

Số liệu chỉ mang tính minh họa. Trong repository thật, cần xác định chính xác số commit hợp lệ, cách ánh xạ file vào module và cách xử lý các module được đổi tên.

Một edge mạnh giữa hai module không nhất thiết có nghĩa cần gộp chúng. Nó có thể cho thấy một hợp đồng chưa rõ, một quy trình nghiệp vụ xuyên module, một API thiếu khả năng hoặc một thay đổi dữ liệu cần phối hợp.

## 10. Phân biệt đồng thay đổi hợp lý và dấu hiệu liên kết chặt

Không phải mọi cặp co-change đều là vấn đề.

### Đồng thay đổi hợp lý

- Source và test tương ứng thường được sửa cùng nhau.
- API và adapter của cùng một module cùng thay đổi để giữ hợp đồng.
- Một tính năng xuyên nhiều module cần phối hợp có chủ đích.
- Schema và migration thay đổi cùng một lần.
- Một quy trình nghiệp vụ có các bước cần được cập nhật đồng bộ.

### Đồng thay đổi cần điều tra

- Hai module được cho là độc lập nhưng thay đổi nhỏ ở một bên thường buộc sửa bên kia.
- Nhiều consumer phải sửa mỗi khi implementation nội bộ của provider đổi.
- Một module thường xuyên cần truy cập cấu trúc dữ liệu nội bộ của module khác.
- Các thay đổi cùng nhau lặp lại dù không có yêu cầu nghiệp vụ xuyên ranh giới.
- Một module có nhiều edge mạnh tới các module khác nhau, cho thấy nó có thể đang đảm nhận quá nhiều trách nhiệm.

Để hiểu một cặp, hãy mở một số commit đại diện và đọc diff. Hỏi: hai phần thay đổi cùng nhau vì một yêu cầu nghiệp vụ chung, vì hợp đồng công khai thay đổi, vì dữ liệu bị chia sẻ, hay vì một bên biết quá nhiều chi tiết của bên kia?

## 11. Tránh kết luận sai từ lịch sử commit

Co-change là tương quan trong dữ liệu lịch sử. Nó không chứng minh quan hệ nhân quả và cũng không đo trực tiếp phụ thuộc lúc chạy.

Một số nguồn gây nhiễu:

- **Commit message hoặc cách chia commit:** một thay đổi có thể được gom vào một commit lớn hoặc chia thành nhiều commit nhỏ.
- **Thói quen của nhóm:** một nhóm có thể luôn commit test và source cùng nhau; nhóm khác tách chúng.
- **Refactor diện rộng:** đổi tên package hoặc format có thể làm nhiều file xuất hiện cùng nhau.
- **Hotspot:** một tệp trung tâm thay đổi trong nhiều commit và tạo edge với nhiều tệp.
- **Tệp sinh tự động:** generated code thay đổi theo schema và có thể tạo ra nhiều cặp giả.
- **Thay đổi dependency:** lock file, build file và nhiều adapter có thể thay đổi cùng nhau.
- **Lịch sử merge:** cách merge nhánh có thể làm số lượng commit quan sát bị thay đổi.
- **Đổi tên và di chuyển:** danh tính tệp bị phân mảnh nếu rename detection không đúng.
- **Thay đổi tổ chức:** chuyển module, nhóm sở hữu hoặc chiến lược release có thể làm lịch sử trước và sau không tương đương.

Nên xem xét nhiều cửa sổ thời gian và kiểm tra thủ công các cặp nổi bật. Một edge mạnh chỉ trong một tuần có thể là sự kiện release; edge tồn tại qua nhiều quý có thể đáng điều tra hơn.

## 12. Phân tích theo cửa sổ thời gian để thấy xu hướng

Thay vì tính một lần trên toàn bộ lịch sử, hãy chia thành các cửa sổ:

- 3 tháng gần nhất.
- 6 tháng gần nhất.
- 12 tháng gần nhất.
- Giai đoạn trước và sau một lần tái cấu trúc.

So sánh giúp trả lời:

- Cặp module nào mới bắt đầu thay đổi cùng nhau?
- Edge nào mạnh dần theo thời gian?
- Một đợt refactor có làm giảm đồng thay đổi giữa hai module không?
- Một module mới có đang tích lũy phụ thuộc với module cũ?
- Một tệp hotspot có làm méo kết quả toàn repository?

Nếu một edge giảm sau khi tách interface hoặc đưa quy tắc vào module sở hữu, đó là tín hiệu tích cực nhưng chưa đủ chứng minh refactor thành công. Cần kết hợp với kiểm tra kiến trúc, test và phản hồi của nhóm phát triển.

## 13. Kết hợp co-change với các chỉ số kiến trúc khác

Co-change cho biết phần nào thường được sửa cùng nhau. Các chỉ số khác trả lời câu hỏi khác:

| Phương pháp | Quan sát | Câu hỏi chính |
|---|---|---|
| Static dependency analysis | Import, call, package dependency | Module phụ thuộc vào module nào ở thời điểm chạy/biên dịch? |
| Co-change analysis | Lịch sử tệp hoặc module được sửa cùng commit | Phần nào thường phải thay đổi cùng nhau? |
| Change frequency | Số lần một tệp/module thay đổi | Phần nào là hotspot? |
| Code ownership | Nhóm hoặc người thường sửa code | Trách nhiệm thay đổi có tập trung ở đâu? |
| Complexity metrics | Độ phức tạp và kích thước code | Phần nào khó hiểu hoặc khó sửa? |
| Contract tests | Cam kết giữa provider và consumer | Thay đổi có giữ được hợp đồng không? |

Một module có ít import nhưng thường xuyên đồng thay đổi với module khác vẫn có thể có liên kết ở mức nghiệp vụ hoặc quy trình. Ngược lại, hai module có nhiều import nhưng hiếm khi thay đổi cùng nhau có thể đang giao tiếp qua một hợp đồng ổn định.

Dùng nhiều nguồn bằng chứng giúp tránh tối ưu một chỉ số riêng lẻ.

## 14. Từ phát hiện co-change đến hành động thiết kế

Khi thấy một cặp module có đồng thay đổi cao, không nên lập tức gộp hoặc tách module. Hãy thực hiện một quy trình điều tra:

1. Chọn các cặp có đủ số lần đồng thay đổi và chỉ số chuẩn hóa đáng chú ý.
2. Đọc diff của một số commit đại diện.
3. Phân loại nguyên nhân: cùng nghiệp vụ, shared data, API thay đổi, test đi cùng source, refactor diện rộng hoặc hotspot.
4. Xác định module nào sở hữu quy tắc và dữ liệu đang thay đổi.
5. Kiểm tra consumer có phụ thuộc vào chi tiết triển khai hay chỉ vào hợp đồng.
6. Đề xuất thay đổi nhỏ: thu hẹp API, đóng gói dữ liệu, chuyển logic về module sở hữu, thêm adapter hoặc tách một trách nhiệm.
7. Viết test ranh giới trước khi refactor.
8. Theo dõi lại co-change trong cửa sổ sau thay đổi và kết hợp đánh giá định tính.

Một ví dụ: `orders` và `shipping` thường thay đổi cùng nhau vì `OrderService` trực tiếp đọc các trường nội bộ của `ShippingPolicy`. Có thể chuyển nhu cầu thành một port `ShippingQuotePort` với request/result rõ ràng, để `orders` chỉ phụ thuộc vào hợp đồng. Tuy nhiên, nếu mỗi yêu cầu thay đổi đều là quy tắc nghiệp vụ xuyên suốt đặt hàng và giao hàng, việc hai module cùng thay đổi có thể là điều đúng đắn.

Mục tiêu là giảm những lần sửa lan truyền không cần thiết, không phải ép chỉ số co-change về 0.

## 15. Ví dụ đọc kết quả co-change

Giả sử trong 120 commit hợp lệ:

| Thống kê | orders | shipping |
|---|---:|---:|
| Số commit có module thay đổi | 24 | 18 |
| Số commit cả hai cùng thay đổi | 12 | 12 |

Khi đó:

\[
P(shipping \mid orders) = \frac{12}{24} = 50\%
\]

\[
P(orders \mid shipping) = \frac{12}{18} \approx 66.7\%
\]

\[
J(orders,shipping) =
\frac{12}{24+18-12} = 40\%
\]

Nếu shipping xuất hiện trong 18/120 commit, tần suất nền là 15%. Lift theo hướng orders đến shipping:

\[
Lift(orders \rightarrow shipping) =
\frac{50\%}{15\%} \approx 3.33
\]

Kết quả cho thấy hai module có mức đồng thay đổi đáng chú ý trong cửa sổ đã chọn. Bước tiếp theo không phải là kết luận chúng phải gộp. Hãy xem 12 commit chung:

- Có bao nhiêu commit thay đổi hợp đồng giữa hai module?
- Bao nhiêu commit chỉ thay đổi source và test?
- Bao nhiêu commit là tính năng xuyên module?
- Bao nhiêu commit là migration hoặc refactor diện rộng?
- Có thay đổi nào ở shipping buộc orders phải sửa dù hợp đồng không đổi?

Chỉ sau khi phân loại nguyên nhân mới có thể đề xuất cải thiện thiết kế.

## 16. Những sai lầm thường gặp

- **Dùng số lần đồng thay đổi tuyệt đối:** bỏ qua tần suất hoạt động của từng tệp.
- **Coi co-change là phụ thuộc trực tiếp:** hai module có thể cùng thay đổi vì một yêu cầu nghiệp vụ.
- **Đếm mỗi dòng tên tệp:** một tệp bị ghi nhiều lần trong commit có thể bị tính lặp.
- **Không xử lý commit lớn:** refactor hoặc format toàn repository tạo ra hàng loạt cặp giả.
- **Không theo dõi rename:** lịch sử của cùng một tệp bị chia thành nhiều node.
- **Gộp source và test:** quan hệ test-source có thể che các cặp module thực sự cần điều tra.
- **Bỏ qua hotspot:** tệp trung tâm tạo edge với hầu hết repository.
- **Chọn ngưỡng tùy tiện:** một chỉ số không có ngưỡng đúng cho mọi quy mô dự án.
- **Kết luận từ một cửa sổ ngắn:** release hoặc sự cố nhất thời có thể chi phối kết quả.
- **Gộp module chỉ vì edge mạnh:** có thể làm tăng phạm vi trách nhiệm và giảm tính độc lập.
- **Cố giảm mọi đồng thay đổi:** thay đổi nghiệp vụ xuyên module đôi khi là cần thiết và có chủ đích.
- **Dùng số liệu mà không đọc diff:** mất ngữ cảnh và dễ đưa ra refactor sai.

## 17. Quy trình thực hành

Khi muốn khảo sát một repository để tìm các module thường thay đổi cùng nhau:

1. **Chọn phạm vi:** xác định repository, nhánh, khoảng thời gian và loại commit cần phân tích.
2. **Thu thập lịch sử:** lấy danh sách commit và trạng thái các tệp được thay đổi, bật nhận diện rename.
3. **Chuẩn hóa danh tính:** xử lý đường dẫn, rename, file generated, lock file và nhóm tệp đặc biệt.
4. **Tạo tập tệp/module theo commit:** loại trùng trong từng commit trước khi tạo cặp.
5. **Tính chỉ số:** số lần chung, xác suất có điều kiện, Jaccard và lift khi đủ dữ liệu.
6. **Lọc nhiễu:** đánh dấu commit quá lớn, hotspot, test/source và thay đổi diện rộng.
7. **Xây dựng đồ thị:** hiển thị node và edge theo ngưỡng có đủ support.
8. **Đọc commit đại diện:** kiểm tra diff và phân loại lý do đồng thay đổi.
9. **Đề xuất thay đổi:** tập trung vào hợp đồng, quyền sở hữu dữ liệu và ranh giới module.
10. **Đánh giá sau refactor:** so sánh các cửa sổ trước/sau và kiểm tra thêm dependency, test cùng chi phí thay đổi.

## 18. Checklist

- [ ] Khoảng thời gian, nhánh và bộ lọc commit được ghi lại.
- [ ] Commit merge, rename và commit diện rộng được xử lý có chủ đích.
- [ ] Mỗi tệp/module chỉ được tính một lần trong mỗi commit.
- [ ] Tệp generated, lock file và test được phân loại phù hợp.
- [ ] Số lần đồng thay đổi được xem cùng tần suất thay đổi riêng.
- [ ] Có chỉ số chuẩn hóa như conditional probability hoặc Jaccard.
- [ ] Lift chỉ được dùng khi có đủ số lần quan sát và mức nền rõ ràng.
- [ ] Module-level aggregation khử trùng lặp tệp trong cùng module.
- [ ] Các cặp nổi bật được kiểm tra bằng diff của commit thực tế.
- [ ] Phân biệt đồng thay đổi nghiệp vụ hợp lý với sửa lan truyền do phụ thuộc.
- [ ] Kết quả được so sánh qua nhiều cửa sổ khi cần.
- [ ] Quyết định refactor được kết hợp với dependency analysis và kiểm thử ranh giới.

Quan sát lịch sử các tệp hoặc mô-đun thay đổi cùng nhau giúp nhóm phát triển nhìn thấy cách hệ thống thực sự tiến hóa. Số lần đồng thay đổi, xác suất có điều kiện, Jaccard và lift có thể làm nổi bật những cặp đáng điều tra; đồ thị và diff cung cấp ngữ cảnh để hiểu nguyên nhân. Khi dùng các tín hiệu này cùng phân tích phụ thuộc và hợp đồng, nhóm có thể tìm ra ranh giới khiến thay đổi lan rộng, cải thiện quyền sở hữu và giảm liên kết không cần thiết mà vẫn giữ các thay đổi nghiệp vụ phối hợp hợp lý.

