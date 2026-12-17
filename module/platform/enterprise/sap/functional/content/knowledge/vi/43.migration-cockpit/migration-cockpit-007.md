# Mô phỏng nạp dữ liệu và phân loại thông báo lỗi theo đối tượng phụ thuộc

## Mục tiêu và phạm vi

Trong SAP_FUNCTIONAL, dữ liệu nạp được phải dùng đúng trong tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Bài này tập trung vào việc mô phỏng di chuyển dữ liệu, lần theo quan hệ phụ thuộc và phân loại lỗi trước khi cho phép nạp thật vào môi trường thử. Đích cuối là đối chiếu được dữ liệu chủ, chứng từ và bút toán giữa các phân hệ, không chỉ có một lượt chạy màu xanh.

Sau bài học, người học có thể:

- Phân biệt chuẩn bị dữ liệu, mô phỏng, nạp thật và kiểm chứng nghiệp vụ.
- Xác định đối tượng tiền nhiệm phải có trước một đối tượng phụ thuộc.
- Nhận diện lỗi gốc, lỗi dây chuyền và sai lệch nghiệp vụ không tạo thông báo lỗi.
- Lập danh sách sửa và phạm vi chạy lại có truy vết, không nạp trùng khoản mở.
- Giải thích vì sao tổng công nợ đúng và sổ cái cân vẫn chưa đủ để chấp nhận dữ liệu.

**Giới hạn thực hành:** chỉ dùng dữ liệu giả lập và môi trường thử có thể đặt lại. Các bước dưới đây là hướng dẫn học tập, không phải lệnh thực hiện trên hệ thống sản xuất. Nhánh Migration Cockpit áp dụng cho di chuyển đối tượng khi triển khai mới; với chuyển đổi hệ thống, dùng công cụ và nhật ký của phương án chuyển đổi để đối chiếu. Không nạp lại bằng Migration Cockpit vào hệ thống vừa chuyển đổi.

Tên ứng dụng, bước xử lý, trường bắt buộc và đối tượng khả dụng phụ thuộc phiên bản SAP S/4HANA, phương án triển khai và cách di chuyển. Trước diễn tập, chọn đúng tài liệu của hệ thống đích và tài liệu từng migration object. Không lấy thứ tự trong ví dụ làm danh sách tiền nhiệm chuẩn cho mọi dự án.

## 1. Hiểu đúng kết quả mô phỏng

### 1.1. Đối tượng, thể hiện và dòng dữ liệu

**Migration object** là đơn vị kỹ thuật mô tả việc di chuyển một loại dữ liệu nghiệp vụ. **Migration object instance** là một thể hiện cụ thể của đối tượng đó. Một thể hiện có thể chứa dữ liệu đầu và nhiều dòng chi tiết; vì vậy một dòng bảng tính không nhất thiết bằng một chứng từ hay một thể hiện.

Ví dụ, một khoản mở có khóa nguồn AR-01 cần được truy vết tới thể hiện di chuyển, khách hàng đích, chứng từ đích và các dòng kế toán liên quan. Không dùng riêng vị trí dòng trong tệp để định danh vì sắp xếp lại tệp có thể đổi vị trí đó.

SAP cung cấp thông tin Dependencies trên màn hình đối tượng, gồm đối tượng tiền nhiệm và kế nhiệm. Tiền nhiệm phải được xử lý trước; kế nhiệm được xử lý sau. Đây là điểm xuất phát để lập thứ tự tải, sau đó bổ sung điều kiện nghiệp vụ của dự án. [SAP Help: The Migration Object Screen](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/96a80316c2da4cb49b7903f0fabecd76.html).

### 1.2. Bốn lớp kết quả không thay thế nhau

| Lớp kiểm tra | Câu hỏi cần trả lời | Bằng chứng cần giữ |
|---|---|---|
| Chuẩn bị đầu vào | Tệp đúng cấu trúc, khóa và phạm vi chưa? | Phiên bản đầu vào, báo cáo khóa trùng, số thể hiện dự kiến |
| Mô phỏng | Dữ liệu có vượt các kiểm tra của bước mô phỏng không? | Mã hoạt động, thể hiện thành công/lỗi, thông báo và mapping liên quan |
| Nạp thật trong môi trường thử | Đối tượng nào thực sự được tạo? | Kết quả nạp, khóa hoặc chứng từ đích, trạng thái từng thể hiện |
| Đối chiếu và thử nghiệp vụ | Đúng người, đúng hạn, đúng tài khoản và dùng được chưa? | Báo cáo nguồn–đích, kiểm tra liên phân hệ, kết quả giao dịch thử |

Với mô phỏng Migration Cockpit, dữ liệu nghiệp vụ không được ghi vào hệ thống đích như khi nạp thật; vẫn có thể xem các thông báo kiểm tra. Tuy nhiên, dữ liệu đã tải lên staging và nhật ký xử lý là những phần riêng của quy trình. Không diễn giải “không ghi dữ liệu nghiệp vụ đích” thành “không có bất kỳ dấu vết xử lý nào”. [SAP Help: The Migration Process, SAP S/4HANA Cloud Public Edition](https://help.sap.com/docs/SAP_S4HANA_CLOUD/d5699934e7004d048c4801b552f3b013/b3fd91a776ea496fa79368613228fa8b.html?q=data+migration).

Hệ quả quan trọng: **mô phỏng thành công dữ liệu chủ không làm dữ liệu chủ đó tồn tại ở đích cho bước kế tiếp**. Nếu bước phụ thuộc cần tham chiếu dữ liệu đã tồn tại, phải bảo đảm tiền nhiệm đã được tạo/nạp hợp lệ trong môi trường thử theo thiết kế diễn tập. Không chạy mô phỏng hai đối tượng liên tiếp rồi mặc định quan hệ tham chiếu đã được thiết lập.

Một số migration object không hỗ trợ mô phỏng. Khi đó không tự ghi “mô phỏng đạt”; ghi rõ bước không áp dụng và thống nhất cách kiểm chứng khác trong môi trường thử. [SAP Help: A Detailed View of the Migration Process](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/5bd777297d2e492292dfe78e8fb1e9f8.html).

## 2. Lập bản đồ phụ thuộc trước khi đọc lỗi

Không nên bắt đầu bằng việc sửa lần lượt từ dòng thông báo đầu tiên xuống cuối. Một lỗi ở dữ liệu chủ có thể làm nhiều chứng từ phụ thuộc cùng thất bại.

Sơ đồ dưới đây biểu diễn **quan hệ nghiệp vụ minh họa**, không phải cam kết tên hay cấu trúc migration object SAP:

~~~text
Cấu hình tổ chức, tài khoản và danh mục mã đã sẵn sàng
    |
    +-- Dữ liệu đối tác đủ vai trò/phạm vi công ty --> Khoản mở phải thu/phải trả
    |
    +-- Dữ liệu vật tư và phạm vi kho/định giá ----> Số lượng và giá trị tồn kho
    |
    +-- Dữ liệu chủ tài sản và thiết lập kế toán -> Giá trị tài sản chuyển sang
~~~

Một bản đồ dùng được cần trả lời ít nhất các câu hỏi sau:

| Nhánh nghiệp vụ | Phải kiểm tra ở tiền nhiệm | Kiểm tra ở đối tượng phụ thuộc |
|---|---|---|
| Phải thu | Đúng khách hàng, vai trò cần dùng, dữ liệu theo công ty, tài khoản đối chiếu phù hợp | Khóa khách, số chứng từ, tiền, tiền tệ, hạn thanh toán và tài khoản |
| Phải trả | Đúng nhà cung cấp và phạm vi kế toán cần thiết | Khoản mở còn phải trả, không thanh toán hoặc nạp trùng |
| Tồn kho | Vật tư, đơn vị tính, nhà máy/kho, thông tin định giá cần thiết | Đúng khóa tồn, lượng và giá trị; đúng lô nếu thuộc phạm vi |
| Tài sản | Dữ liệu chủ, công ty, lớp tài sản và thiết lập liên quan | Nguyên giá, hao mòn và giá trị còn lại được đối chiếu riêng |

Các điều kiện này có thể là dữ liệu cần nạp, dữ liệu đã tồn tại, hoặc cấu hình phải chuẩn bị trước. Không phải mọi điều kiện đều là một migration object để tải lên.

Trong mô-đun chức năng, quan hệ phụ thuộc còn vượt ra ngoài kế toán: vật tư có thể được dùng trong mua hàng, bán hàng hoặc sản xuất; đối tác có thể cần phạm vi bán hàng hoặc mua hàng theo quy trình thử. Không mở rộng dữ liệu bằng phỏng đoán. Chỉ bổ sung phạm vi đã được xác định trong bài thử và tài liệu đối tượng.

**Điểm dừng:** nếu không biết tiền nhiệm đã tồn tại hay mới chỉ mô phỏng thành công, chưa cho phép chạy đối tượng phụ thuộc. Kiểm tra bằng khóa đích, vai trò/phạm vi cần dùng và kết quả nạp, không chỉ nhìn tên đối tượng.

## 3. Phân loại thông báo theo hai trục

### 3.1. Trục thứ nhất: mức độ thông báo

SAP phân biệt Error, Warning, Success và Information. Error cần xử lý trước khi tiếp tục mô phỏng hoặc di chuyển; Warning cần được phân tích về mức độ liên quan. Màn hình thông báo cho phép lọc theo hành động và loại thông báo, xem số thể hiện liên quan rồi đi vào các thể hiện đó. [SAP Help: Viewing Messages](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/29193bf0ebdd4583930b2176cb993268/b912e10421894a9cb7fa496d59af592e.html).

Quy tắc làm việc của bài thử:

- **Error:** chặn phạm vi bị ảnh hưởng, xác định gốc và kiểm tra lại sau sửa.
- **Warning:** ghi người đánh giá, ảnh hưởng và quyết định; không bỏ qua chỉ vì không màu đỏ.
- **Success:** chỉ chứng minh bước/thể hiện được báo thành công, không chứng minh toàn bộ nội dung đúng nghiệp vụ.
- **Information:** đọc trong ngữ cảnh hoạt động, nhất là phạm vi và số lượng đã xử lý.

### 3.2. Trục thứ hai: nguyên nhân và nơi chịu trách nhiệm

Bảng sau là khung phân tích của dự án, không phải tên nhóm lỗi mặc định của SAP. Nội dung thông báo là ví dụ diễn giải, không phải nguyên văn hay mã lỗi SAP.

| Nhóm nguyên nhân | Dấu hiệu cần tìm | Nơi xử lý chính | Phạm vi kiểm tra lại |
|---|---|---|---|
| Cấu trúc/định dạng | Thiếu cột/quan hệ đầu–chi tiết, ngày hoặc số không đúng mẫu | Người chuẩn bị dữ liệu | Cấu trúc và tất cả thể hiện bị tác động |
| Dữ liệu chủ chưa đủ | Thiếu trường bắt buộc, sai vai trò hoặc thiếu phạm vi công ty | Chủ dữ liệu và tư vấn chức năng | Dữ liệu chủ trước, rồi các khoản tham chiếu |
| Phụ thuộc chưa đáp ứng | Không tìm thấy đối tác, vật tư hoặc khóa được tham chiếu | Người điều phối tải và chủ đối tượng tiền nhiệm | Tiền nhiệm và các kế nhiệm trong bản đồ phụ thuộc |
| Mapping/chuyển đổi khóa | Chưa xác nhận mapping, mã đích không hợp lệ, nhiều mã nguồn bị gộp sai | Chủ mapping và người kiểm tra độc lập | Toàn bộ thể hiện dùng mapping đó, kể cả thể hiện trước đó thành công |
| Cấu hình/quyền/kỹ thuật | Phạm vi tổ chức, kỳ hạch toán, quyền hoặc tác vụ xử lý không phù hợp | Nhóm chức năng, vận hành hoặc phân quyền | Hoạt động bị ảnh hưởng sau khi điều kiện được sửa hợp lệ |
| Khóa trùng/tải lại | Một khóa nguồn dẫn đến nhiều bản ghi đích ngoài thiết kế | Điều phối tải và chủ nghiệp vụ | Lịch sử lượt chạy, kết quả đã tạo và thủ tục phục hồi |
| Sai nghiệp vụ nhưng hợp lệ kỹ thuật | Khách hàng đích tồn tại nhưng là khách sai; tổng tiền vẫn đúng | Chủ nghiệp vụ và chủ mapping | Đối chiếu từng khoản mở và báo cáo tổng hợp |

Đừng gộp “dữ liệu chủ thiếu trường” và “khoản mở không tìm thấy đối tác” thành hai việc độc lập nếu việc thứ hai là hậu quả của việc thứ nhất. Ngược lại, một thông báo “không tìm thấy” cũng có thể do mapping sai dù dữ liệu chủ đúng đã tồn tại. Phải kiểm tra đường nối khóa trước khi kết luận thiếu dữ liệu.

### 3.3. Đếm thể hiện, không cộng số thông báo

Một thể hiện có thể có nhiều thông báo. Một thông báo tổng hợp có thể liên quan nhiều thể hiện. Vì vậy:

- Không cộng số ở các dòng thông báo để suy ra số chứng từ lỗi.
- Lập tập khóa thể hiện duy nhất cho từng phạm vi mô phỏng.
- Tách số thể hiện thành công, thất bại, chưa xử lý và bị chặn theo trạng thái thực tế.
- Giữ khóa nguồn trong bảng theo dõi, kể cả khi màn hình dùng mã thể hiện kỹ thuật.

Chỉ so số lượng sau khi xác nhận hai báo cáo cùng đơn vị đếm, cùng bộ lọc và cùng lượt chạy.

## 4. Quy trình mô phỏng có kiểm soát

### Bước 1: Đóng băng phạm vi và đường cơ sở

Ghi hệ thống/client thử, phiên bản SAP, phương án di chuyển, mã lượt chạy và thời điểm chốt. Lưu bản đầu vào cùng phiên bản bảng mapping. Xác nhận có phương án đặt lại hoặc đảo hợp lệ nếu bước nạp thật tạo dữ liệu sai.

Định nghĩa trước các kiểm soát: số khóa nguồn duy nhất, số thể hiện dự kiến, tổng tiền theo tiền tệ, tổng theo đối tác, tài khoản và hạn thanh toán. Với tồn kho, thêm lượng và khóa tồn; với tài sản, tách nguyên giá và hao mòn. Không dùng một tổng tiền chung để thay thế các chiều này.

### Bước 2: Kiểm tra khóa trước khi đưa vào công cụ

Kiểm tra tính duy nhất, phần ký tự có ý nghĩa, quy tắc bỏ khoảng trắng và quy tắc thêm số không đầu. Khi chuẩn hóa, giữ cả mã nguồn gốc và mã chuẩn hóa để phát hiện hai mã gốc biến thành cùng một mã.

Nếu hai khách hàng thật bị gộp thành một khóa, dừng để sửa quy tắc. Không dùng sửa tay ở bước sau để che mất bằng chứng va chạm khóa.

### Bước 3: Chuẩn bị đối tượng và mapping

Với nhánh staging của bài học, chuẩn bị tệp/staging đúng mẫu của đối tượng đích, thực hiện bước chuẩn bị và xử lý các mapping task theo giao diện của phiên bản đang dùng. Việc đưa tệp lên staging không đồng nghĩa đã tạo đối tác hay chứng từ nghiệp vụ.

Rà soát mapping bằng cặp mã nguồn gốc–khóa đích, không chỉ bằng mô tả tên. Kiểm tra mọi đối tượng dùng chung mapping khi thay đổi giá trị. Nếu công cụ không cho sửa tại trạng thái hiện tại, dùng thủ tục hiệu chỉnh/lượt thử mới được hỗ trợ; không sửa trực tiếp bảng ứng dụng.

### Bước 4: Chạy mô phỏng theo phụ thuộc

Xác nhận tiền nhiệm cần dùng đã hiện diện hợp lệ ở đích thử. Chọn phạm vi thể hiện cần mô phỏng, ghi thời điểm bắt đầu/kết thúc và theo dõi hoạt động tới trạng thái cuối. Không coi một job đã được khởi động là một lượt mô phỏng hoàn tất.

Sau khi chạy, lọc đúng hành động Simulation và đúng đối tượng/lượt hoạt động. Nếu giao diện tổng hợp nhiều lần chạy, dùng thông tin hoạt động và thời gian để phân biệt, không lấy thông báo cũ làm kết quả mới.

### Bước 5: Ghi lỗi gốc và mức ảnh hưởng

Với mỗi vấn đề, lưu:

- Đối tượng, thể hiện kỹ thuật, khóa nguồn và khóa đích dự kiến.
- Bước phát sinh, nội dung/mã thông báo thực tế, thời gian và hoạt động.
- Mức độ thông báo, nhóm nguyên nhân, lỗi gốc hay lỗi dây chuyền.
- Đối tượng tiền nhiệm, những khóa phụ thuộc bị ảnh hưởng, người sửa và người kiểm tra.
- Phiên bản sửa, phạm vi cần chạy lại và bằng chứng đóng lỗi.

Sao chép chính xác thông báo thật vào nhật ký; không thay bằng thông báo ví dụ trong bài.

### Bước 6: Sửa và kiểm tra lại có giới hạn rõ

Sửa điều kiện tiền nhiệm trước, xác nhận kết quả rồi chạy lại kế nhiệm liên quan. Nếu sửa mapping dùng chung, phạm vi hồi quy có thể lớn hơn số thể hiện từng báo lỗi. Nếu chỉ mô phỏng thì không cần “đảo chứng từ mô phỏng”, nhưng vẫn phải xử lý đầu vào/staging/mapping theo trạng thái được hỗ trợ.

Nếu đã nạp thật sai, phải xử lý dữ liệu đã tạo bằng thủ tục được phê duyệt trong môi trường thử trước khi tải lại. Tạo project mới không tự xóa chứng từ đã có. Không nạp thêm để hy vọng hai lượt sai tự bù nhau.

### Bước 7: Cho phép nạp thử và đối chiếu

Chỉ chuyển sang nạp thật trong môi trường thử khi các lỗi chặn đã được đóng, cảnh báo có quyết định, mapping được kiểm tra và phạm vi nạp được phê duyệt. Sau nạp, đối chiếu kết quả tạo thực tế. Mô phỏng đạt không bảo đảm nạp thật sẽ không có lỗi mới; nếu có, ghi riêng dưới hành động Migration.

## 5. Bài thực hành CD-09: đề bài

### 5.1. Dữ liệu dùng trong bài

Công ty CT09 dùng VND. Ảnh nguồn chốt lúc **20:00 ngày 30/09/2026, giờ Việt Nam**. Đích là môi trường thử có thể đặt lại. Các số trong bảng dưới tính bằng **triệu đồng**; khi chuẩn bị tệp nạp phải dùng đơn vị, định dạng tiền và hướng dẫn của mẫu SAP, không nhập số 80 với ý nghĩa 80 đồng.

| Khóa nguồn | Khách nguồn | Khóa đích đúng | Phải thu | Hạn thanh toán |
|---|---|---|---:|---|
| AR-01 | A-09 | BP-A | 80 | 25/09/2026, đã quá hạn tại lúc chốt |
| AR-02 | B-09 | BP-B | 50 | 12/10/2026, chưa đến hạn tại lúc chốt |

Tổng phải thu là 130. Các kiểm soát liên phân hệ còn lại của ảnh chốt gồm phải trả 70, tồn kho 60, nguyên giá tài sản 120, hao mòn lũy kế 30 và tiền gửi 40. Tồn kho tương ứng 100 chiếc × 600.000 đồng. Giá trị còn lại tài sản là 90, không phải một khoản cần ghi thêm vào sổ cái.

Bảng cân đối thử có Nợ: phải thu 130, tồn kho 60, nguyên giá 120, tiền 40; Có: hao mòn 30, phải trả 70, vốn 250. Mỗi bên là 350. Nếu nạp khoản mở đã tạo số dư tài khoản đối chiếu thì không nhập thêm số dư tổng tương ứng.

### 5.2. Nhánh thử âm độc lập: dữ liệu chủ bị từ chối

Trên một nhánh thử riêng, dùng mapping đúng và trạng thái đích không có BP-B sẵn để che lỗi. Bỏ một trường được xác định là bắt buộc cho BP-B theo đối tượng, vai trò và cấu hình của môi trường thử. Ghi rõ trường đã bỏ trong biên bản, không tự giả định cùng một trường luôn bắt buộc ở mọi phiên bản.

Mục tiêu là kiểm tra việc từ chối dữ liệu chủ và cách chặn/tải lại khoản phụ thuộc. Nếu lỗi bị phát hiện ở bước chuẩn bị thay vì Simulation, ghi đúng bước đó. Không đưa nhánh thử âm này vào tổng kết quả R1/R2 của nhánh bên dưới.

### 5.3. Nhánh R1: sai khóa nhưng số tổng vẫn đúng

Trong R1, quy tắc chuẩn hóa đã rút A-09 và B-09 thành cùng khóa 09. Bảng mapping được sửa tay nhưng ghép nhầm:

- AR-01 → BP-B.
- AR-02 → BP-A.

Cả hai đối tác đích đều tồn tại và đủ điều kiện dùng trong nhánh này. Sau nạp thử vẫn có hai khoản phải thu, tổng 130 và sổ cái cân. Giữ nguyên nhật ký R1 để điều tra.

Yêu cầu không cho phép lệch khóa, số lượng hoặc tiền trên bất kỳ khoản mở nào. Không cộng dồn các nhánh thử độc lập.

### 5.4. Nhiệm vụ của người học

1. Vẽ quan hệ phụ thuộc tối thiểu cho nhánh dữ liệu chủ và khoản mở. Đánh dấu bước nào chỉ mô phỏng, bước nào đã tạo dữ liệu đích.
2. Lập nhật ký nhánh thử âm: lỗi gốc, lỗi phụ thuộc dự kiến, người sửa và thứ tự kiểm tra lại. Giải thích vì sao không thể kết luận “mô phỏng BP-B đạt nên AR-02 chắc chắn đạt”.
3. Với R1, xác định sai lệch theo quy ước **đích trừ nguồn**, theo từng đối tác và theo từng khoản mở. Xác định ai đang mang khoản quá hạn.
4. Nêu hành động cần làm trước R2 để không còn chứng từ sai hay nạp chồng. Chỉ ra phạm vi cần kiểm tra lại sau sửa mapping.
5. Đặt tiêu chí đạt cho việc chạy lại cùng đầu vào R2. Phân biệt kiểm tra không tạo bản ghi trùng với yêu cầu công cụ phải báo thành công lại.
6. Lập một gói bằng chứng để trưởng tài chính có thể kiểm tra công nợ và sổ cái mà không cần tin vào lời báo “đã hết lỗi”.

Không đọc phần tự đối chiếu trước khi hoàn thành bảng kết quả và đề xuất thứ tự chạy lại.

## 6. Tự đối chiếu và giải thích

### 6.1. Nhánh thử âm: sửa tiền nhiệm trước

Lỗi gốc là BP-B thiếu dữ liệu bắt buộc trong phạm vi đã xác định. Nếu BP-B chưa được tạo ở đích, AR-02 có nguy cơ thất bại khi kiểm tra tham chiếu tới BP-B. Đây là lỗi dây chuyền trong bài thử; không phải lý do để chuyển AR-02 sang một khách hàng khác cho công cụ chạy qua.

Không khẳng định trước một mã lỗi hay số thông báo cố định. Công cụ có thể chặn sớm, hiển thị nhiều thông báo cho cùng thể hiện hoặc chưa xử lý khoản phụ thuộc. Kết quả phải phản ánh trạng thái quan sát được.

Thứ tự khắc phục:

1. Lưu kết quả từ chối và xác nhận BP-B chưa được tạo hợp lệ; giữ mapping đúng.
2. Bổ sung trường bắt buộc bằng dữ liệu được chủ dữ liệu xác nhận.
3. Chuẩn bị lại và mô phỏng BP-B nếu đối tượng hỗ trợ; xử lý mọi lỗi/cảnh báo liên quan.
4. Nạp BP-B vào môi trường thử theo quyền đã duyệt; kiểm tra đúng khóa, vai trò/phạm vi công ty và dữ liệu cần dùng.
5. Chuẩn bị/mô phỏng lại AR-02 rồi mới nạp thử; kiểm tra vẫn là khoản 50 của BP-B, hạn 12/10/2026.
6. Kiểm tra các thể hiện khác dùng BP-B hoặc cùng mapping nếu nằm trong phạm vi. Không chạy lại mù toàn bộ dữ liệu đã tạo.

BP-A/AR-01 không tự trở thành lỗi chỉ vì BP-B thiếu trường. Tuy nhiên, việc có tiếp tục phần độc lập hay chặn cả gói là quyết định kiểm soát của diễn tập; phải ghi rõ, không suy đoán từ tổng số thông báo.

### 6.2. R1: lỗi nghiệp vụ không nhất thiết sinh lỗi SAP

Theo từng đối tác:

| Đối tác | Phải thu đúng tại nguồn | Phải thu R1 ở đích | Đích trừ nguồn |
|---|---:|---:|---:|
| BP-A | 80 | 50 | -30 |
| BP-B | 50 | 80 | +30 |
| Tổng | 130 | 130 | 0 |

Theo từng khoản mở:

| Khóa nguồn | Cần có | R1 thực tế | Kết luận |
|---|---|---|---|
| AR-01 | BP-A, 80, hạn 25/09/2026 | BP-B, 80, hạn 25/09/2026 | Sai khách hàng; khoản quá hạn thuộc sai đối tác |
| AR-02 | BP-B, 50, hạn 12/10/2026 | BP-A, 50, hạn 12/10/2026 | Sai khách hàng; khoản chưa đến hạn thuộc sai đối tác |

Tiền từng khoản không đổi nhưng liên kết khóa sai. BP-B đang mang khoản quá hạn 80 của BP-A. Chênh lệch tổng bằng 0 do -30 và +30 bù nhau, không phải vì dữ liệu đúng. Sổ cái vẫn cân vì lỗi đổi khách không nhất thiết thay đổi tổng ghi Nợ/Có.

Hai tầng nguyên nhân cần ghi riêng:

- **Lỗi gốc ở chuẩn hóa:** mất phần nhận diện A/B khi biến cả hai mã thành 09.
- **Lỗi ở mapping sửa tay:** hai khoản bị hoán đổi đối tác.

Sửa riêng hai dòng mapping giúp khắc phục lượt thử nhưng chưa loại bỏ nguy cơ quy tắc chuẩn hóa gây lỗi trở lại. Cần giữ mã nguồn đầy đủ và thêm kiểm tra phát hiện nhiều mã nguồn gốc về cùng khóa chuẩn hóa trước lần chạy tiếp theo.

### 6.3. R2: sửa đúng và không tạo trùng

Đánh dấu hai thể hiện sai của R1, lưu khóa nguồn, khóa đích sai và khóa đích đúng. Sửa mapping có kiểm tra độc lập: AR-01 → BP-A, AR-02 → BP-B.

Vì R1 trong đề đã nạp thử, trước R2 phải đặt lại đích hoặc xử lý đảo hợp lệ theo thủ tục của môi trường thử. Lưu bằng chứng trạng thái sau xử lý. Không xóa bảng ứng dụng và không nạp thêm hai khoản đúng lên trên hai khoản sai.

Sau R2, tiêu chí tối thiểu là:

- AR-01 có đúng một khoản hợp lệ: BP-A, 80, hạn 25/09/2026.
- AR-02 có đúng một khoản hợp lệ: BP-B, 50, hạn 12/10/2026.
- Không còn khoản R1 sai đối tác trong phạm vi số dư được chấp nhận.
- Tổng phải thu vẫn 130; chênh lệch BP-A và BP-B đều bằng 0.
- Khóa chứng từ, tài khoản và các chiều liên quan khớp bảng đối chiếu được ký.
- Những cảnh báo còn lại có người đánh giá và quyết định bằng chứng.

Thử gửi lại cùng đầu vào R2 phải giữ đúng một khoản hợp lệ cho mỗi khóa nguồn. Cơ chế thực tế có thể bỏ qua, từ chối đã tồn tại hoặc yêu cầu kiểm soát ngoài công cụ tùy đối tượng và trạng thái. Bài thử không giả định Migration Cockpit tự chống trùng trong mọi tình huống. Nếu hệ thống tạo thêm bản ghi, ca kiểm tra thất bại; dừng và xử lý thay vì chấp nhận tổng mới.

Nếu dùng đảo hợp lệ, lịch sử kỹ thuật có thể còn chứng từ gốc và chứng từ đảo. Phải chỉ rõ chứng từ nào đã đảo, quan hệ đảo và khoản mở hợp lệ còn hiệu lực; không đánh đồng số bản ghi lịch sử với số khoản mở được chấp nhận.

## 7. Gói bằng chứng và cổng chấp nhận

Một gói kết quả tối thiểu gồm ba phần có mục đích khác nhau:

| Phần | Nội dung | Điều chứng minh |
|---|---|---|
| Nhật ký kỹ thuật | Project, đối tượng, hoạt động, trạng thái, thông báo, số thể hiện, thời gian, phiên bản đầu vào/mapping | Điều gì đã chạy và lỗi nào đã được xử lý |
| Đối chiếu nghiệp vụ | Khóa nguồn–đích, đối tác, chứng từ, hạn, tiền, tài khoản; lượng/giá trị của nhánh liên quan | Dữ liệu đúng trong phạm vi yêu cầu |
| Biên bản chấp nhận/quyết định | Người thực hiện, người kiểm tra, ngoại lệ, người ký và quyết định | Ai chịu trách nhiệm và có cho phép bước tiếp theo hay không |

Trưởng tài chính ký đối chiếu công nợ và sổ cái. Nếu gói nạp bao gồm tồn kho thì trưởng kho ký lượng và giá trị; trưởng vận hành xác nhận thời gian và khả năng phục hồi. Trạng thái kỹ thuật không thay thế chữ ký nghiệp vụ hay quyết định cuối của ban chỉ đạo.

Với CT09, bộ kiểm soát Nợ 350/Có 350 và phải thu 130 là cần thiết, nhưng phải đi kèm đối chiếu chi tiết. Không ghi thêm tài sản thuần 90 lên trên nguyên giá 120 và hao mòn 30. Không nhập lại số dư tài khoản đối chiếu đã được tạo bởi khoản mở.

Trong bản sao sau R2, một thử nghiệm thu 20 triệu cho AR-01 chỉ có ý nghĩa khi tiền được gắn đúng khoản và đúng khách. Kết quả cần kiểm tra là BP-A còn 60, BP-B còn 50, tổng phải thu còn 110 và tiền gửi tăng từ 40 lên 60. Giao dịch này là thử nghiệp vụ sau nạp, không phải Simulation của Migration Cockpit; phải loại khỏi biên bản số dư chốt 20:00.

Đơn ngoại tuyến OFF-09 phát sinh lúc 21:55 cũng nằm ngoài ảnh chốt 20:00. Theo dõi riêng để nhập đúng một lần trên hệ thống được chọn sau khi mở giao dịch, không dùng nó để giải thích chênh lệch của bộ dữ liệu nạp.

## 8. Danh sách kiểm tra cuối bài

- [ ] Đã ghi đúng hệ thống thử, phiên bản, phương án, thời điểm và mã lượt chạy.
- [ ] Phân biệt dữ liệu ở staging với dữ liệu nghiệp vụ đã tạo tại đích.
- [ ] Xác định được tiền nhiệm thật sự tồn tại, không chỉ mô phỏng thành công.
- [ ] Đọc thông báo theo đúng hành động, đối tượng, thể hiện và thời gian.
- [ ] Phân biệt mức độ thông báo với nguyên nhân lỗi.
- [ ] Số thể hiện không được suy ra bằng cách cộng số thông báo.
- [ ] Nhánh thiếu BP-B tách riêng với nhánh R1 hoán đổi khách.
- [ ] R1 giữ được nhật ký và chứng minh được -30/+30 theo đối tác.
- [ ] R2 không nạp chồng; chạy lại không tạo thêm khoản mở cho cùng khóa nguồn.
- [ ] Đối chiếu chi tiết không bị thay bằng tổng phải thu 130 hoặc sổ cái cân 350.
- [ ] Giao dịch thu thử và OFF-09 không trộn vào ảnh chốt.
- [ ] Bằng chứng kỹ thuật, đối chiếu nghiệp vụ và quyết định được lưu riêng, có liên kết.

**Kết luận:** mô phỏng giúp phát hiện nhiều lỗi trước khi tạo dữ liệu nghiệp vụ, còn bản đồ phụ thuộc giúp sửa đúng nơi và chạy lại đúng phạm vi. Chỉ kết hợp kết quả công cụ với đối chiếu khóa nguồn–đích, chứng từ và số liệu liên phân hệ mới đủ cơ sở chấp nhận một lượt nạp.
