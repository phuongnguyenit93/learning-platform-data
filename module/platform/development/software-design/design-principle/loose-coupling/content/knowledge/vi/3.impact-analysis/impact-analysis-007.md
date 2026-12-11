# Theo dõi những tệp hoặc mô-đun thường phải sửa cùng nhau

Một dấu hiệu thực tế của liên kết chặt là mỗi lần thay đổi một phần của hệ thống, nhóm phát triển thường phải sửa thêm một số tệp hoặc mô-đun khác. Những tệp đó có thể không gọi trực tiếp nhau, không nằm trong cùng một package và thậm chí thuộc các lớp kiến trúc khác nhau. Tuy vậy, lịch sử thay đổi cho thấy chúng thường xuất hiện cùng nhau trong một commit hoặc một yêu cầu hợp nhất.

Hiện tượng này được gọi là **liên kết thay đổi** (change coupling hoặc co-change): hai thành phần có xu hướng được sửa trong cùng một đơn vị thay đổi. Theo dõi hiện tượng đó giúp phát hiện các quan hệ phụ thuộc chưa được thể hiện rõ trong thiết kế, tìm vùng kiến trúc có chi phí thay đổi cao và xác định nơi cần xem xét lại ranh giới mô-đun.

Lịch sử cùng thay đổi là bằng chứng để điều tra, không phải kết luận tự động rằng hai thành phần phải được gộp lại. Một cặp tệp có thể thường xuyên thay đổi cùng nhau vì chúng thực sự chia sẻ một quy tắc nghiệp vụ; cũng có thể vì nhóm luôn cập nhật kiểm thử cùng mã nguồn, vì một đợt định dạng hàng loạt hoặc vì quy trình phát hành. Cần kết hợp số liệu với nội dung thay đổi và kiến thức miền trước khi quyết định thiết kế.

## 1. Liên kết thay đổi cho biết điều gì?

Giả sử mỗi lần nhóm sửa OrderService.java, họ thường sửa thêm OrderPolicy.java và OrderServiceTest.java. Có thể tồn tại một trong các tình huống sau:

- OrderService và OrderPolicy cùng thực hiện một quy tắc nghiệp vụ nhưng trách nhiệm bị chia qua hai mô-đun. Thay đổi chính sách buộc phải cập nhật cả hai.
- OrderServiceTest là kiểm thử trực tiếp cho OrderService. Việc hai tệp thay đổi cùng nhau là bình thường và có thể phản ánh quy trình kiểm thử tốt.
- Một yêu cầu tính năng lớn thường sửa cả ba tệp cùng một lúc, nhưng không có quan hệ phụ thuộc bền vững giữa chúng.

Chỉ nhìn vào số lần cùng xuất hiện sẽ chưa phân biệt được các trường hợp này. Dữ liệu co-change trả lời câu hỏi **các tệp thường được sửa cùng nhau đến mức nào**. Việc đọc diff, nội dung commit, mô tả pull request và cấu trúc mã nguồn giúp trả lời câu hỏi **vì sao chúng cùng thay đổi**.

Liên kết thay đổi bổ sung một góc nhìn cho các cách phân tích khác:

| Cách phân tích | Quan sát điều gì? | Có thể bỏ sót điều gì? |
| --- | --- | --- |
| Đồ thị phụ thuộc mã nguồn | Import, lời gọi, kiểu tham chiếu và quan hệ build | Phụ thuộc ngữ nghĩa hoặc quy trình không thể hiện bằng tham chiếu trực tiếp |
| Sơ đồ cộng tác lúc chạy | Thành phần nào gọi hoặc trao đổi dữ liệu với thành phần nào | Các thay đổi phải phối hợp dù không cùng tham gia một luồng chạy |
| Lịch sử cùng thay đổi | Tệp hoặc mô-đun nào thường được sửa trong cùng commit/PR | Nguyên nhân và ý nghĩa nghiệp vụ của sự đồng xuất hiện |

Ví dụ, hai dịch vụ không gọi trực tiếp nhau nhưng cùng phải cập nhật khi định nghĩa trạng thái đơn hàng thay đổi. Đồ thị import có thể không cho thấy quan hệ đó; lịch sử commit có thể làm lộ ra cặp thay đổi lặp lại. Đây là manh mối để kiểm tra xem hai dịch vụ có đang chia sẻ một hợp đồng nghiệp vụ chưa được quản lý tốt hay không.

## 2. Thu thập lịch sử thay đổi từ Git

Git lưu danh sách tệp được sửa trong từng commit. Có thể dùng dữ liệu đó làm nguồn ban đầu để thống kê các cặp tệp cùng xuất hiện.

Ví dụ, xem các commit không phải merge trong một khoảng thời gian:

~~~bash
git log --no-merges --since="12 months ago" --format="commit %H" --name-only
~~~

Kết quả chứa mã commit và các đường dẫn tệp của commit tương ứng. Có thể xem các thay đổi của một commit cụ thể bằng:

~~~bash
git show --stat --oneline <commit-id>
~~~

Hoặc tìm lịch sử của một tệp:

~~~bash
git log --follow --oneline -- path/to/OrderService.java
~~~

--follow hữu ích khi tệp được đổi tên, nhưng chỉ theo dõi một đường dẫn tại một thời điểm. Với báo cáo toàn hệ thống, cần xử lý đổi tên và di chuyển tệp nhất quán để tránh coi một tệp trước và sau khi đổi tên thành hai thành phần không liên quan.

### Chọn đơn vị thay đổi trước khi đếm

Đơn vị thống kê ảnh hưởng trực tiếp đến kết quả:

- **Commit:** phù hợp khi mỗi commit thường biểu diễn một thay đổi có ý nghĩa. Nếu một tính năng được chia thành nhiều commit nhỏ, quan hệ giữa các tệp có thể bị đánh giá thấp.
- **Pull request (PR):** phù hợp khi một PR đại diện cho một thay đổi hoàn chỉnh đã được review. Nhiều commit trong cùng PR được gom thành một đơn vị, giúp nhận diện các tệp cùng tham gia một công việc.
- **Nhóm commit theo tác vụ:** hữu ích khi quy trình phát triển chia một công việc qua nhiều PR hoặc commit, nhưng cần có metadata đáng tin cậy để nhóm.

Không nên trộn lẫn các đơn vị trong cùng một báo cáo. Nếu báo cáo dùng commit, một cặp tệp cùng PR nhưng nằm ở các commit riêng biệt có thể không được tính là cùng thay đổi. Nếu dùng PR, các tệp có thể được tính cùng nhau dù chúng được sửa ở các thời điểm khác nhau trong quá trình triển khai tính năng.

Một số lệnh Git giúp kiểm tra thủ công dữ liệu trước khi phân tích:

~~~bash
# Xem các tệp trong một commit
git diff-tree --no-commit-id --name-status -r <commit-id>

# Xem lịch sử thay đổi của một tệp
git log --oneline -- path/to/OrderPolicy.java

# Xem thống kê tệp của một PR sau khi đã hợp nhất vào nhánh hiện tại
git show --stat -m <merge-commit>
~~~

Lệnh và cách lưu PR phụ thuộc vào nền tảng quản lý mã nguồn và quy ước merge của nhóm. Nếu nền tảng cung cấp API hoặc báo cáo PR, dữ liệu PR thường cần được lấy riêng; Git thuần không luôn giữ được ranh giới PR sau khi squash hoặc rebase.

## 3. Chuẩn hóa dữ liệu trước khi tính toán

Một báo cáo co-change chỉ có ý nghĩa khi dữ liệu đầu vào được làm sạch và có cùng quy ước. Trước khi đếm, hãy xác định:

1. **Phạm vi thời gian:** ví dụ 6 hoặc 12 tháng gần nhất. Khoảng quá ngắn có thể ít dữ liệu; khoảng quá dài có thể phản ánh kiến trúc đã thay đổi từ lâu.
2. **Nhánh và kho mã:** chọn nhánh chính hoặc lịch sử đã tích hợp; tránh đếm trùng commit do nhiều nhánh chứa cùng một thay đổi.
3. **Đơn vị thay đổi:** commit, PR hay nhóm tác vụ. Ghi rõ lựa chọn trong báo cáo.
4. **Danh sách tệp hợp lệ:** cân nhắc loại trừ tệp sinh tự động, thư viện vendor, file build, snapshot hàng loạt hoặc lock file nếu chúng làm nhiễu câu hỏi đang nghiên cứu.
5. **Đường dẫn chuẩn:** chuẩn hóa dấu phân cách, chữ hoa/thường theo quy tắc hệ thống, đường dẫn đã đổi tên và cách nhận diện mô-đun.
6. **Thay đổi hàng loạt:** đánh dấu hoặc tách riêng commit chỉ định dạng mã, cập nhật bản quyền, nâng phiên bản diện rộng hoặc di chuyển thư mục.

Không nên loại bỏ máy móc mọi tệp kiểm thử, cấu hình hoặc migration. Chúng có thể là một phần quan trọng của quan hệ thay đổi. Hãy giữ lại dữ liệu cần thiết cho câu hỏi phân tích, đồng thời gắn loại tệp để người đọc có thể lọc và diễn giải đúng.

Ví dụ, nếu mọi lần cập nhật dependency đều sửa package-lock.json, cặp đó có tần suất cao nhưng chưa chắc biểu thị liên kết thiết kế giữa hai mô-đun nghiệp vụ. Ngược lại, nếu một thay đổi chính sách giá luôn sửa cả PricingPolicy và CheckoutService, đây có thể là dấu hiệu hai trách nhiệm đang bị phân tán.

## 4. Đếm cặp tệp và đọc các chỉ số

Với mỗi đơn vị thay đổi, tạo tập hợp các tệp đã được sửa. Sau đó, đếm số đơn vị có chứa từng tệp và số đơn vị chứa đồng thời từng cặp tệp.

Giả sử lịch sử minh họa có các thay đổi:

| Đơn vị thay đổi | Các tệp được sửa |
| --- | --- |
| C1 | OrderService.java, OrderPolicy.java, OrderServiceTest.java |
| C2 | OrderService.java, PaymentAdapter.java, PaymentAdapterTest.java |
| C3 | OrderService.java, OrderPolicy.java, OrderServiceTest.java |
| C4 | InvoiceService.java, InvoicePolicy.java, InvoiceServiceTest.java |
| C5 | OrderService.java, OrderPolicy.java, OrderServiceTest.java |

Trong ví dụ này:

- OrderService.java xuất hiện trong 4 đơn vị thay đổi.
- OrderPolicy.java xuất hiện trong 3 đơn vị.
- Hai tệp này cùng xuất hiện trong 3 đơn vị.
- OrderService.java và PaymentAdapter.java cùng xuất hiện trong 1 đơn vị.

Một số chỉ số hữu ích:

**Số lần cùng thay đổi (co-change count):** số đơn vị thay đổi có chứa cả hai tệp. Đây là số đếm thô, dễ giải thích, nhưng thường thiên về các tệp có tần suất thay đổi cao.

**Độ hỗ trợ (support):** tỷ lệ đơn vị thay đổi có chứa cả hai tệp trên tổng số đơn vị được phân tích.

\[
\operatorname{support}(A,B)=\frac{n(A\cap B)}{N}
\]

Trong đó n(A∩B) là số đơn vị chứa cả A và B, còn N là tổng số đơn vị thay đổi hợp lệ.

**Độ tin cậy có hướng (confidence):** tỷ lệ những lần A thay đổi mà B cũng thay đổi. Chỉ số này cho biết khi A được sửa, B thường xuất hiện cùng đến mức nào.

\[
\operatorname{confidence}(A\rightarrow B)=
\frac{n(A\cap B)}{n(A)}
\]

Confidence A → B có thể khác confidence B → A vì hai tệp có tần suất thay đổi khác nhau.

**Jaccard:** tỷ lệ số lần cùng thay đổi trên số lần ít nhất một trong hai tệp thay đổi.

\[
J(A,B)=\frac{n(A\cap B)}{n(A\cup B)}
\]

Jaccard nằm trong khoảng 0 đến 1. Giá trị gần 1 nghĩa là hai tệp thường xuất hiện cùng nhau trong tập dữ liệu đang xét. Giá trị thấp cho thấy chúng thường thay đổi riêng rẽ.

**Lift:** so sánh confidence với xác suất nền để B thay đổi. Chỉ số này giúp nhận ra cặp có xu hướng cùng xuất hiện nhiều hơn mức có thể giải thích bởi việc B vốn thay đổi thường xuyên.

\[
\operatorname{lift}(A\rightarrow B)=
\frac{\operatorname{confidence}(A\rightarrow B)}
{n(B)/N}
\]

Lift lớn hơn 1 cho thấy B xuất hiện cùng A nhiều hơn tỷ lệ nền của B trong tập dữ liệu. Khi số quan sát rất nhỏ, lift có thể tăng cao bất thường; cần xem cả số lần cùng thay đổi và số lần xuất hiện của từng tệp.

### Ví dụ đọc chỉ số

Với dữ liệu C1–C5 ở trên, cặp OrderService.java và OrderPolicy.java cùng xuất hiện 3 lần. OrderService.java xuất hiện 4 lần, OrderPolicy.java xuất hiện 3 lần, và có 5 đơn vị thay đổi.

| Chỉ số | Giá trị | Diễn giải |
| --- | ---: | --- |
| Co-change count | 3 | Cùng xuất hiện trong ba đơn vị thay đổi |
| Support | 3/5 = 0,60 | 60% đơn vị thay đổi chứa cả hai |
| Confidence OrderService → OrderPolicy | 3/4 = 0,75 | 75% lần sửa OrderService cũng sửa OrderPolicy |
| Confidence OrderPolicy → OrderService | 3/3 = 1,00 | Mọi lần sửa OrderPolicy trong mẫu đều sửa OrderService |
| Jaccard | 3/4 = 0,75 | Ba trong bốn đơn vị có ít nhất một tệp xuất hiện chứa cả hai |
| Lift OrderService → OrderPolicy | 0,75 / 0,60 = 1,25 | Cặp xuất hiện cùng nhiều hơn 1,25 lần so với tỷ lệ nền của OrderPolicy |

Đây chỉ là dữ liệu nhỏ để minh họa phép tính, không phải ngưỡng đánh giá cho một dự án thật. Trong dự án thực, nên kết hợp số lần cùng thay đổi tối thiểu, confidence hoặc Jaccard, lift và tổng số thay đổi của từng tệp. Một cặp chỉ cùng xuất hiện hai lần không nên được xem là bằng chứng mạnh dù tỷ lệ tính được rất cao.

## 5. Từ cặp tệp đến mô-đun và cụm thay đổi

Phân tích từng cặp tệp có thể tạo ra danh sách dài. Để tìm vấn đề ở cấp kiến trúc, hãy ánh xạ đường dẫn tệp sang mô-đun hoặc thành phần sở hữu:

| Đường dẫn tệp | Mô-đun được quy về |
| --- | --- |
| orders/OrderService.java | Orders |
| orders/OrderPolicy.java | Orders |
| payments/PaymentAdapter.java | Payments |
| billing/InvoiceService.java | Billing |
| billing/InvoicePolicy.java | Billing |

Sau khi ánh xạ, tính lại số lần cùng thay đổi giữa các mô-đun. Ví dụ, nếu nhiều tệp thuộc Orders và Payments thường cùng xuất hiện trong các PR, đó là tín hiệu cần kiểm tra ranh giới tích hợp giữa hai mô-đun.

Có thể biểu diễn kết quả thành một mạng:

- Mỗi nút đại diện cho một tệp hoặc mô-đun.
- Mỗi cạnh nối hai nút có cùng xuất hiện trong một đơn vị thay đổi.
- Trọng số cạnh là số lần cùng thay đổi hoặc một chỉ số chuẩn hóa như Jaccard.
- Cụm nút có nhiều cạnh mạnh gợi ý một nhóm thành phần thường được thay đổi cùng nhau.

~~~mermaid
flowchart LR
    subgraph O["Cụm Orders"]
        A[OrderService]
        B[OrderPolicy]
        C[OrderServiceTest]
        A --- B
        A --- C
        B --- C
    end
    subgraph P["Cụm Payments"]
        D[PaymentAdapter]
        E[PaymentAdapterTest]
        D --- E
    end
    A -. "cùng thay đổi đôi khi" .-> D
~~~

Sơ đồ chỉ minh họa cách đọc một cụm co-change. Trong báo cáo thật, độ dày hoặc nhãn cạnh nên thể hiện trọng số đã tính; không nên vẽ mọi cặp từng xuất hiện đúng một lần như thể chúng có độ mạnh tương đương.

Khi tổng hợp ở cấp mô-đun, cần thống nhất cách gán tệp. Một tệp dùng chung có thể thuộc nhiều thành phần; nếu gán nó vào mọi mô-đun, số lần co-change sẽ bị nhân lên. Hãy xác định quy tắc sở hữu chính, hoặc đánh dấu riêng các tệp dùng chung để diễn giải kết quả chính xác.

## 6. Xác minh nguyên nhân trước khi thay đổi thiết kế

Một cặp có chỉ số cao là ứng viên để điều tra. Trước khi gộp mô-đun, tạo interface hoặc di chuyển mã, hãy xem một số commit/PR đại diện:

1. Đọc mô tả thay đổi và liên kết với issue hoặc yêu cầu nghiệp vụ.
2. Xem diff của cả hai tệp để xác định chúng được sửa vì cùng một quy tắc hay chỉ vì cùng một đợt thay đổi.
3. Kiểm tra một tệp có phải kiểm thử, fixture, snapshot, generated file hoặc cấu hình phụ trợ cho tệp còn lại không.
4. Xem cặp thay đổi có lặp lại qua nhiều tác giả, nhiều loại yêu cầu và nhiều giai đoạn hay chỉ tập trung ở một đợt refactor.
5. Đối chiếu với đồ thị phụ thuộc mã nguồn, luồng runtime, hợp đồng API và mô hình nghiệp vụ.

Có thể phân loại kết quả điều tra như sau:

| Nguyên nhân có thể | Dấu hiệu | Hướng xử lý |
| --- | --- | --- |
| Chia sẻ một quy tắc nghiệp vụ | Diff của hai mô-đun thường sửa cùng chính sách hoặc bất biến | Xem xét quyền sở hữu chính sách, ranh giới mô-đun và hợp đồng |
| Mã nguồn và kiểm thử tương ứng | Tệp test thay đổi cùng implementation để giữ kiểm thử cập nhật | Thường là quan hệ mong muốn; duy trì kiểm thử gần mã nguồn |
| Hợp đồng dữ liệu dùng chung | Cập nhật schema hoặc kiểu dữ liệu buộc nhiều bên thay đổi | Quản lý phiên bản hợp đồng, tương thích ngược và kiểm thử hợp đồng |
| Thay đổi diện rộng | Định dạng, đổi tên, cập nhật license hoặc nâng phiên bản | Tách khỏi phân tích kiến trúc hoặc gắn nhãn riêng |
| Quy trình phát hành | Nhiều mô-đun phải cập nhật cùng một lần triển khai | Xem xét ranh giới phát hành và khả năng triển khai độc lập |
| Công việc phối hợp theo kế hoạch | Cùng PR nhưng không có quan hệ kỹ thuật bền vững | Kiểm tra issue/PR và không tự động thay đổi cấu trúc mã |

Một quan hệ cùng thay đổi có thể có ích. Ví dụ, implementation và unit test thường nên thay đổi cùng nhau. Mục tiêu không phải giảm mọi cạnh trong mạng co-change, mà là nhận diện những cạnh phản ánh phụ thuộc không mong muốn hoặc làm cho thay đổi nghiệp vụ khó được cô lập.

## 7. Chuyển kết quả phân tích thành cải thiện thiết kế

Sau khi xác minh nguyên nhân, chọn cách xử lý theo loại vấn đề:

**Nếu một quy tắc nghiệp vụ bị phân tán:** xác định thành phần sở hữu chính sách, gom logic liên quan về ranh giới phù hợp hoặc cung cấp một hợp đồng rõ ràng để các bên khác sử dụng.

**Nếu hai mô-đun cùng thay đổi vì cấu trúc dữ liệu nội bộ bị chia sẻ:** xem xét đóng gói dữ liệu, tạo kiểu dữ liệu công khai có chủ đích, quản lý schema và tránh để các bên phụ thuộc vào chi tiết lưu trữ của nhau.

**Nếu nhiều mô-đun cùng thay đổi vì một API không ổn định:** xác định contract, phiên bản và chính sách tương thích; bổ sung kiểm thử hợp đồng để phát hiện thay đổi phá vỡ bên sử dụng.

**Nếu các mô-đun chỉ cùng thay đổi do phối hợp triển khai:** cân nhắc tách lịch phát hành, hỗ trợ triển khai tương thích từng bước hoặc xác định lại ranh giới dịch vụ. Không cần tạo abstraction trong mã nguồn nếu nguyên nhân thực sự nằm ở quy trình release.

**Nếu co-change chỉ giữa mã nguồn và kiểm thử:** giữ chúng gần nhau, bảo đảm test phản ánh hành vi công khai và tránh dùng số liệu đó như bằng chứng rằng thiết kế đang liên kết chặt.

Ví dụ, nếu OrderService, OrderPolicy và OrderServiceTest cùng thay đổi thường xuyên, có thể xác định OrderPolicy là phần chính sách mà OrderService điều phối. Nếu chính sách thuộc cùng một khái niệm miền và luôn thay đổi đồng thời, cân nhắc đặt chúng trong cùng module Orders. Nếu OrderPolicy được nhiều mô-đun sử dụng, giữ một hợp đồng miền ổn định có thể phù hợp hơn việc sao chép hoặc di chuyển chính sách vào một bên gọi.

Sau thay đổi, tiếp tục theo dõi số liệu trong cùng phạm vi và cùng cách tính. Một cải thiện có thể thể hiện ở việc giảm các cặp co-change ngoài ranh giới dự kiến, giảm số mô-đun phải sửa cho một loại yêu cầu, hoặc làm rõ rằng một cặp thường thay đổi cùng nhau là quan hệ chủ ý. Không nên chỉ tối ưu điểm số; cần xem chi phí review, kiểm thử, triển khai và khả năng hiểu mã.

## 8. Thiết lập báo cáo theo dõi định kỳ

Một báo cáo có thể được tạo theo chu kỳ, chẳng hạn mỗi tháng hoặc mỗi quý, với các phần sau:

| Phần báo cáo | Nội dung nên có |
| --- | --- |
| Phạm vi dữ liệu | Kho mã, nhánh, khoảng thời gian, đơn vị thay đổi và bộ lọc |
| Cặp tệp nổi bật | Co-change count, support, confidence, Jaccard hoặc lift |
| Cặp mô-đun nổi bật | Các mô-đun có xu hướng cùng thay đổi và số PR/commit liên quan |
| Cụm thay đổi | Nhóm tệp thường cùng xuất hiện, có trọng số cạnh |
| Bằng chứng | Liên kết commit/PR và ví dụ diff đại diện |
| Diễn giải | Nguyên nhân được xác minh, giả thuyết còn mở và mức độ tin cậy |
| Hành động | Người phụ trách, thay đổi thiết kế hoặc quy trình dự kiến, cách kiểm tra kết quả |

Để so sánh qua thời gian, hãy giữ cách lọc và đơn vị thống kê ổn định. Nếu chuyển từ commit sang PR hoặc thay đổi khoảng thời gian, cần ghi rõ vì đường cơ sở đã khác. Có thể dùng cửa sổ trượt 6 hoặc 12 tháng để thấy xu hướng mới, đồng thời giữ một báo cáo dài hạn để nhận biết những quan hệ tồn tại bền vững.

Không nên tự động gửi cảnh báo chỉ vì một cặp vừa vượt ngưỡng. Hãy yêu cầu số quan sát tối thiểu, bỏ qua hoặc gắn nhãn thay đổi hàng loạt, rồi đưa các cặp nổi bật vào buổi review kiến trúc. Một con số là tín hiệu ưu tiên xem xét; quyết định kỹ thuật vẫn cần bằng chứng về nguyên nhân.

## 9. Giới hạn và sai lệch cần lưu ý

Lịch sử Git phản ánh cách nhóm làm việc và cách họ ghi nhận thay đổi. Nó không phải bản đồ hoàn chỉnh của mọi phụ thuộc trong hệ thống.

- **Cùng commit không có nghĩa là phụ thuộc trực tiếp.** Một PR có thể gom nhiều thay đổi độc lập để tiện review hoặc phát hành.
- **Không cùng commit không có nghĩa là độc lập.** Một thay đổi có thể được chia thành nhiều commit, hoặc phía sử dụng được cập nhật ở repository khác.
- **Tần suất cao có thể do tệp nền tảng.** File cấu hình, schema dùng chung hoặc module trung tâm có thể xuất hiện trong nhiều thay đổi vì nhiều lý do khác nhau.
- **Đổi tên và di chuyển tệp làm đứt chuỗi lịch sử.** Cần chuẩn hóa đường dẫn và kiểm tra các thay đổi rename để tránh đếm nhầm.
- **Thay đổi sinh tự động làm nhiễu số liệu.** Generated code, snapshot và lock file có thể cùng thay đổi theo quy tắc công cụ.
- **Lịch sử không đại diện cho tương lai.** Kiến trúc, nhóm sở hữu và quy trình phát triển có thể đã thay đổi; quan hệ cũ không nhất thiết còn đúng.
- **Repository riêng biệt che khuất phụ thuộc liên kho.** Nếu consumer và provider nằm ở các kho khác nhau, cần ghép thêm metadata PR, phiên bản API hoặc dữ liệu phát hành.

Vì vậy, không nên đặt một ngưỡng phổ quát như “Jaccard trên 0,7 là liên kết chặt”. Ngưỡng có ý nghĩa phụ thuộc vào kích thước kho mã, tần suất thay đổi, cách nhóm tạo commit/PR và mức độ nhiễu của dữ liệu. Hãy dùng ngưỡng để xếp hạng ứng viên trong cùng dự án, sau đó xác minh bằng nội dung thay đổi.

## 10. Kết luận

Theo dõi các tệp hoặc mô-đun thường phải sửa cùng nhau là một cách phát hiện liên kết thay đổi từ lịch sử phát triển. Bằng cách thu thập danh sách tệp theo commit hoặc PR, chuẩn hóa dữ liệu, tính tần suất co-change và ánh xạ kết quả lên mô-đun, nhóm có thể tìm ra những vùng thay đổi thường lan qua nhiều thành phần.

Giá trị của phân tích nằm ở bước xác minh: đọc diff, hiểu yêu cầu nghiệp vụ, đối chiếu hợp đồng và xác định nguyên nhân cùng thay đổi. Từ đó mới quyết định nên gom trách nhiệm, ổn định hợp đồng, tách quy trình phát hành hay giữ nguyên quan hệ mã nguồn–kiểm thử. Theo dõi lại sau cải tiến giúp đánh giá liệu thay đổi có làm giảm chi phí phối hợp và tác động dây chuyền hay không.
