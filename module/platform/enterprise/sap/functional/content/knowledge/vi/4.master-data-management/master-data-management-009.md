# Thiết kế quy trình tạo, sửa, phê duyệt và kiểm soát dữ liệu trùng

Một bản ghi dữ liệu chủ có thể được tạo hợp lệ về kỹ thuật nhưng vẫn không nên đưa vào sử dụng: nhà cung cấp đã tồn tại dưới tên viết khác, vật tư dùng sai đơn vị, đối tượng chi phí chưa đúng thời điểm hiệu lực hoặc dữ liệu mới chưa được phê duyệt theo trách nhiệm nghiệp vụ.

SAP functional cần thiết kế một quy trình trả lời được: **ai yêu cầu, dữ liệu nào được kiểm tra, ai quyết định, khi nào dữ liệu có hiệu lực và làm sao tránh tạo lại cùng một đối tượng**. Quy trình phải bao phủ cả tạo mới, sửa, mở rộng phạm vi, xử lý ngoại lệ và sửa các bản ghi trùng đã có.

Bài học trình bày thiết kế nghiệp vụ áp dụng cho dữ liệu chủ phục vụ tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Công cụ thực hiện có thể là chức năng của ERP, SAP Master Data Governance, một workflow hoặc giải pháp khác theo phạm vi triển khai. Không mặc định mọi hệ thống SAP đã có sẵn đúng luồng phê duyệt và cơ chế kiểm tra được mô tả dưới đây.

## 1. Chốt đối tượng được quản trị và nơi dữ liệu có hiệu lực

Không bắt đầu bằng việc vẽ các ô “tạo → duyệt → xong”. Trước hết xác định đối tượng và phạm vi thay đổi.

| Đối tượng | Ví dụ nội dung cần quản trị | Quy trình bị ảnh hưởng |
|---|---|---|
| Đối tác/nhà cung cấp/khách hàng | Danh tính, vai trò, địa chỉ, dữ liệu kế toán hoặc mua/bán theo phạm vi | Mua, bán, công nợ và giao nhận |
| Vật tư | Nhận diện, đơn vị, quy đổi, dữ liệu mua, bán, kho, định giá và sản xuất | Lượng tồn, nguồn cung, giá trị và kế hoạch |
| Tài khoản/đối tượng chi phí | Phân loại, phạm vi, hiệu lực và thuộc tính sử dụng | Bút toán, phân bổ và báo cáo chi phí |
| Dữ liệu sản xuất | BOM, routing, work center, production version | Nhu cầu, thực hiện, năng lực và giá thành |
| Dữ liệu điều kiện hoặc danh mục liên quan | Giá, mã phân loại và giá trị được phép theo thiết kế | Xác định trên chứng từ và kết quả giao dịch |

Một yêu cầu có thể chỉ sửa phần chung hoặc chỉ mở rộng một phạm vi tổ chức. Cùng một đối tác cần thêm dữ liệu cho C200 không nhất thiết phải tạo đối tác mới. Cùng vật tư cần dùng tại P200 không nhất thiết cần mã vật tư thứ hai.

Cũng phải chốt **hệ thống nguồn có thẩm quyền** cho từng nhóm dữ liệu. ERP có thể làm chủ thuộc tính kế toán, trong khi một hệ thống kỹ thuật làm chủ cấu trúc sản phẩm theo kiến trúc đã thống nhất. Không cho hai hệ thống tự sửa cùng thuộc tính mà chưa có quy tắc ưu tiên, hiệu lực và xử lý xung đột.

## 2. Tách các loại yêu cầu

| Loại yêu cầu | Mục đích | Kiểm tra trọng tâm |
|---|---|---|
| Tạo mới | Chưa có đối tượng tương ứng trong phạm vi quản trị | Nhận diện thực thể, dữ liệu trùng và tính đầy đủ |
| Sửa | Thay đổi thuộc tính của đối tượng đang có | Trước/sau, nguồn xác nhận, tác động và hiệu lực |
| Mở rộng | Bổ sung vai trò, plant, công ty hoặc phạm vi hợp lệ | Tái sử dụng đối tượng đúng, dữ liệu theo phạm vi và assignment |
| Chặn/ngừng sử dụng | Hạn chế các nghiệp vụ đã xác định | Phạm vi chặn và cách xử lý chứng từ đang mở |
| Đánh dấu cho xử lý cuối vòng đời | Chuẩn bị ngừng dùng/lưu trữ theo cơ chế được phép | Điều kiện, tham chiếu và lịch sử |
| Hợp nhất/làm sạch trùng | Giải quyết nhiều bản ghi cho cùng thực thể theo chính sách | Danh tính, mã được giữ, dữ liệu có thẩm quyền và quan hệ giao dịch |

Chặn không đồng nghĩa xóa; đánh dấu không đồng nghĩa dữ liệu lịch sử đã biến mất. Hợp nhất dữ liệu cũng không tự chuyển toàn bộ chứng từ và số dư từ mã cũ sang mã mới.

Nếu người dùng chọn nhầm tạo mới thay vì mở rộng, quy trình cần cho phép trả lại hoặc chuyển loại yêu cầu với dấu vết rõ ràng. Không tạo mã mới chỉ vì biểu mẫu đã được điền gần xong.

## 3. Thiết kế vai trò và trách nhiệm quyết định

Các tên sau là vai trò nghiệp vụ, không bắt buộc tương ứng một vai trò kỹ thuật hoặc một người riêng biệt trong mọi doanh nghiệp.

| Vai trò | Trách nhiệm chính |
|---|---|
| Người yêu cầu | Nêu nhu cầu, phạm vi, ngày cần và bằng chứng nguồn |
| Data steward/người phụ trách chất lượng | Kiểm tra đầy đủ, chuẩn hóa, tìm trùng và xử lý điểm chưa rõ |
| Chủ dữ liệu nghiệp vụ | Xác nhận danh tính, ý nghĩa và chính sách sử dụng |
| Chuyên gia theo nhóm | Xác nhận kế toán, mua/bán, kho, sản xuất hoặc chi phí trong phạm vi được giao |
| Người phê duyệt | Quyết định chấp nhận/từ chối theo loại thay đổi và thẩm quyền |
| Người/hệ thống kích hoạt | Ghi thay đổi đã được chấp nhận thành dữ liệu có hiệu lực |
| Người vận hành tích hợp | Theo dõi phân phối, lỗi và xác nhận hệ thống nhận |

Không bắt mọi thay đổi qua cùng số cấp duyệt. Có thể thiết kế theo nhóm trường và tác động, miễn là quy tắc rõ.

Ví dụ, sửa một mô tả nội bộ có thể dùng tuyến duyệt khác thay đổi đơn vị cơ sở hoặc thuộc tính định giá. Đổi dữ liệu thanh toán của nhà cung cấp cần người có trách nhiệm xác nhận nguồn và phạm vi tác động theo chính sách doanh nghiệp, thay vì chỉ dựa vào một email được đính kèm.

### Phân tách người tạo và người quyết định

Nếu thiết kế yêu cầu người đề nghị không tự phê duyệt, cần kiểm tra quyền hiệu lực trên tất cả vai trò mà người đó có, không chỉ tên vai trò chính. Cần cả cơ chế ủy quyền/người thay thế khi người duyệt vắng mặt; việc ủy quyền phải có phạm vi và dấu vết.

Không dùng tài khoản chung để vừa tạo vừa duyệt rồi coi hai bước trên workflow đã chứng minh có hai người độc lập.

## 4. Xây dựng trạng thái có ý nghĩa

Một mô hình trạng thái tham khảo:

```mermaid
flowchart TD
    D[Nháp] --> S[Gửi yêu cầu]
    S --> V[Kiểm tra dữ liệu và trùng]
    V --> R[Cần bổ sung]
    R --> S
    V --> A[Chờ phê duyệt]
    A --> X[Từ chối hoặc hủy yêu cầu]
    A --> P[Đã phê duyệt]
    P --> T[Kiểm tra lại và kích hoạt]
    T --> E[Lỗi kích hoạt]
    E --> T
    T --> F[Đã có hiệu lực tại nguồn]
    F --> I[Phân phối nếu có]
    I --> Q[Đã xác nhận tại đích]
```

Đây là mô hình nghiệp vụ để thiết kế, không phải danh sách trạng thái chuẩn cho mọi sản phẩm SAP.

| Trạng thái | Điều cần cam kết |
|---|---|
| Nháp | Có thể chưa đủ dữ liệu; chưa được dùng như dữ liệu chủ mới đã có hiệu lực |
| Cần bổ sung | Có nội dung cần sửa và người chịu trách nhiệm, không chỉ thông báo chung |
| Chờ phê duyệt | Nội dung, phạm vi và bằng chứng được cố định đủ để người duyệt đánh giá |
| Đã phê duyệt | Chấp nhận đúng tập thay đổi được trình; chưa tự chứng minh ghi dữ liệu thành công |
| Đã có hiệu lực tại nguồn | Dữ liệu đã được ghi nhận theo cơ chế nguồn quản trị |
| Đã xác nhận tại đích | Đúng dữ liệu/phiên bản đã được hệ thống nhận áp dụng trong phạm vi yêu cầu |
| Từ chối/hủy | Giữ được lý do và trạng thái kết thúc; không kích hoạt ngoài quyết định |

SAP MDG là một ví dụ có xử lý theo change request với workflow, staging, phê duyệt, activation và distribution. Tuy nhiên, phải kiểm tra sản phẩm, phiên bản, mô hình dữ liệu và thiết kế đang triển khai trước khi dùng làm phương án. [Nguồn: SAP Master Data Governance 9.2](https://help.sap.com/docs/SAP_MASTER_DATA_GOVERNANCE/db97296fe85d45f9b846e8cd2a580fbd).

Một phê duyệt thành công vẫn có thể đi kèm lỗi activation; cần tách hai bằng chứng. SAP cũng có tài liệu về hiện tượng activation thất bại sau khi hoàn tất duyệt trong các môi trường MDG được nêu. [Nguồn: SAP KBA 3397024](https://userapps.support.sap.com/sap/support/knowledge/en/3397024).

## 5. Quy định rõ thay đổi nào cần phê duyệt lại

Người duyệt phải biết chính xác nội dung được chấp nhận. Nếu dữ liệu thay đổi sau quyết định, không giữ nguyên một trạng thái duyệt mà không kiểm tra.

Thiết kế cần xác định:

- Những trường nào có thể sửa khi yêu cầu đang chờ duyệt.
- Sửa trường nào làm trả lại bước kiểm tra hoặc phê duyệt.
- Nhận xét hoặc tài liệu bổ sung có làm thay đổi nội dung nghiệp vụ không.
- Người duyệt xem dữ liệu trước/sau và phạm vi tổ chức bằng cách nào.
- Hai yêu cầu cùng sửa một đối tượng được khóa, xếp thứ tự hoặc kiểm tra xung đột ra sao.
- Nếu dữ liệu đang có hiệu lực đã đổi trong lúc chờ, phải đối chiếu lại điều gì.

Ví dụ, yêu cầu chỉ đổi địa chỉ được duyệt nhưng trước activation lại đổi thêm điều kiện thanh toán. Quyết định duyệt địa chỉ không tự bao phủ trường mới. Cần chạy lại tuyến kiểm tra/phê duyệt tương ứng.

Không ghi đè im lặng thay đổi của yêu cầu khác. Có thể dùng kiểm tra phiên bản dữ liệu trước/sau hoặc cơ chế phù hợp công cụ; tiêu chí nghiệp vụ là xung đột được nhận diện và có quyết định, không mất một thay đổi đã được chấp thuận.

## 6. Chuẩn hóa dữ liệu để tìm kiếm, không làm mất danh tính

Trước tìm trùng, có thể cần chuẩn hóa những khác biệt về định dạng:

- Khoảng trắng, chữ hoa/thường và dấu câu theo quy tắc phù hợp.
- Địa chỉ và các thành phần địa chỉ.
- Mã định danh theo loại và phạm vi phát hành.
- Mã nhà sản xuất, quy cách vật tư và đơn vị.
- Các cách viết tắt được doanh nghiệp chấp nhận.

Luôn phân biệt **giá trị để so khớp** với **giá trị nghiệp vụ cần lưu**. Không xóa phần hậu tố pháp nhân hoặc số phân biệt địa điểm chỉ để hai tên trông giống nhau. Không biến mã có số 0 đầu thành số rồi làm mất ký tự định danh.

Đối với tiếng Việt, tìm kiếm không phân biệt dấu có thể giúp phát hiện ứng viên, nhưng tên có dấu gốc vẫn cần được giữ và kiểm tra. Một biểu thức chuẩn hóa tốt cho tìm kiếm không tự là một quy tắc sửa tên chính thức.

## 7. Định nghĩa trùng theo từng loại đối tượng

“Trùng” phải gắn với ý nghĩa thực thể, không chỉ một trường giống nhau.

### 7.1. Đối tác, nhà cung cấp và khách hàng

| Dữ kiện | Giá trị trong kiểm tra | Giới hạn |
|---|---|---|
| Số định danh đáng tin cậy | Tín hiệu mạnh khi cùng loại, cùng phạm vi và được xác minh | Có thể thiếu, nhập sai hoặc cần phân biệt cấp đơn vị |
| Tên và địa chỉ | Hữu ích cho tìm tương tự | Nhiều thực thể có tên giống; một thực thể có nhiều địa chỉ |
| Điện thoại/email | Bổ sung ngữ cảnh | Có thể dùng chung hoặc thay đổi |
| Thông tin thanh toán | Có thể giúp điều tra | Không dùng riêng làm bằng chứng hai thực thể là một |
| Vai trò và phạm vi tổ chức | Phân biệt tạo mới với mở rộng | Cùng đối tác có thể có nhiều vai trò hợp lệ |

Không gộp hai pháp nhân chỉ vì cùng tập đoàn, địa chỉ hoặc tài khoản liên hệ. Ngược lại, một đối tác cần thêm vai trò khách hàng và nhà cung cấp có thể không cần hai danh tính chung nếu mô hình cùng chính sách cho phép dùng một đối tượng.

### 7.2. Vật tư

Tên “bu-lông M8” chưa đủ xác nhận cùng vật tư. Cần tiêu chí kỹ thuật và sử dụng như kích thước, cấp vật liệu, tiêu chuẩn, hãng/mã nhà sản xuất, đơn vị, quy cách hoặc thuộc tính truy vết có liên quan.

Hai vật tư có thể thay thế nhau nhưng vẫn không phải bản ghi trùng. Khả năng thay thế là một quan hệ nghiệp vụ riêng cần được thiết kế, không phải lý do tự hợp nhất mã.

Cũng cần chính sách về bao gói: cùng hàng trong đơn vị thay thế hay hàng có quy cách/đặc tính riêng cần mã khác? Quyết định phải được các bên sử dụng xác nhận.

### 7.3. Đối tượng chi phí và dữ liệu sản xuất

Hai trung tâm chi phí cùng tên có thể hợp lệ ở phạm vi hoặc hiệu lực khác. Hai BOM alternative cho cùng thành phẩm cũng có thể là hai phương án sản xuất hợp lệ, không phải trùng cần xóa.

Khi tìm trùng, giữ khóa tổ chức, ngày hiệu lực, vai trò và mục đích sử dụng. Bỏ các chiều này dễ biến dữ liệu hợp lệ thành một nhóm trùng giả.

## 8. Dùng mức tương tự để phân luồng, không thay quyết định nghiệp vụ

Một công cụ có thể trả điểm so khớp giữa các bản ghi. Điểm đó phụ thuộc thuật toán, trường, trọng số, chuẩn hóa và tập dữ liệu. Không tự đọc điểm 95 như xác suất 95% rằng hai đối tượng là một nếu công cụ không cung cấp ý nghĩa được hiệu chỉnh như vậy.

SAP mô tả duplicate check trong MDG để tìm các bản ghi đối tác có khả năng trùng và đưa ra kết quả so khớp; thiết lập tìm kiếm/so khớp cần được cấu hình phù hợp. [Nguồn: SAP Help — Duplicate Check](https://help.sap.com/docs/SAP_ERP_SPV/de1b9c94c8594d6f94fe66ae423d5d70/4d523f354bf74b049cfd5f59aa56aac4.html).

Một chính sách giả định có thể là:

| Kết quả | Hành vi mục tiêu |
|---|---|
| Trùng định danh mạnh đã xác nhận, không có lý do tách hợp lệ | Dừng tạo mới và chuyển sang xem bản ghi hiện có/mở rộng |
| Có ứng viên tương tự nhưng chưa đủ kết luận | Data steward xem xét và lưu quyết định |
| Không tìm thấy ứng viên trong phạm vi đã kiểm | Cho đi tiếp các kiểm tra khác; không cam kết không thể có trùng |
| Ngoại lệ tách bản ghi được chấp nhận | Ghi lý do, phạm vi, người duyệt và điều kiện sử dụng |

Các điểm ngưỡng phải được kiểm chứng bằng dữ liệu mẫu của doanh nghiệp. Không sao chép một ngưỡng từ dự án khác rồi xem đó là giá trị chuẩn SAP.

### 8.1. Đo cả báo nhầm và bỏ sót

Hai loại lỗi có tác động khác nhau:

- Báo trùng nhầm làm chậm tạo dữ liệu hoặc dẫn đến gộp sai đối tượng.
- Bỏ sót làm tiếp tục sinh mã trùng, phân tán giao dịch và báo cáo.

Dùng tập mẫu có kết luận của người phụ trách, gồm cặp trùng thật và cặp tương tự nhưng khác thực thể. Đánh giá kết quả theo nhóm đối tượng/ngôn ngữ/phạm vi nếu chúng có đặc điểm khác nhau.

Ví dụ, trong một bộ mẫu kiểm tra có 20 cặp trùng thật và 80 cặp không trùng: công cụ đưa ra 25 cảnh báo, gồm 18 cặp trùng thật và 7 cặp báo nhầm. Khi đó:

```text
Tỷ lệ đúng trong số cảnh báo = 18 / 25 = 72%.
Tỷ lệ tìm được trong số cặp trùng thật = 18 / 20 = 90%.
Bỏ sót = 2 cặp trùng thật.
```

Đây là phép đo trên bộ mẫu đã chọn, không phải kết luận chất lượng của mọi dữ liệu tương lai. Cần kiểm tra việc các cặp có đại diện và độc lập phù hợp mục đích đánh giá hay không.

## 9. Tìm trùng cả yêu cầu đang xử lý và dữ liệu đang hoạt động

Chỉ kiểm tra dữ liệu active có thể để lọt hai người đồng thời xin tạo cùng một đối tượng.

Tình huống:

```text
09:00 — Yêu cầu CR01 tạo NCC mới, chưa active.
09:05 — CR02 tạo cùng thực thể, tìm active chưa thấy.
10:00 — Cả hai được duyệt và cùng kích hoạt.
```

Thiết kế cần xác định có kiểm các yêu cầu đang xử lý không, cách nhận diện cùng thực thể, và cách xử lý khi một yêu cầu khác đã active trước.

Tiêu chí mục tiêu:

- Có thể nhận ra ứng viên đang chờ, không chỉ dữ liệu hoạt động.
- Trước activation, kiểm tra lại các điều kiện dễ thay đổi như trùng và xung đột.
- Gửi lại cùng một yêu cầu hoặc thông điệp không tạo thêm mã trái thiết kế.
- Có liên kết để đóng/chuyển hướng yêu cầu bị trùng mà vẫn giữ lịch sử.

Cơ chế thực hiện có thể là khóa, kiểm tra lại, quản lý yêu cầu hoặc phương án khác theo công cụ. Không khẳng định có sẵn chỉ vì màn hình có nút duplicate check.

## 10. Tình huống: tạo nhà cung cấp hay mở rộng bản ghi đã có?

### 10.1. Dữ liệu

Doanh nghiệp có bản ghi BP01 cho “Công ty An Bình”, định danh giả lập ID-AB-01, địa chỉ đã xác nhận. BP01 có dữ liệu nhà cung cấp cho C100/O100; chưa có phần sử dụng cho C200/O200.

Mua hàng gửi CR01 với tên “CTY AN BINH”, cùng định danh ID-AB-01 và cùng địa chỉ theo nguồn đã xác minh, yêu cầu mua tại C200/O200.

Các giả định:

1. Hai cách viết tên thuộc cùng một thực thể trong tình huống; định danh giả lập chỉ phục vụ học tập.
2. Chính sách và mô hình đích cho phép dùng một đối tác chung với dữ liệu theo phạm vi tổ chức.
3. C200/O200 và quan hệ phục vụ plant P200 đã được thiết lập hợp lệ.
4. Nguồn thông tin và dữ liệu bắt buộc cho phần mở rộng đã có; chưa có giao dịch mới cho yêu cầu này.

### 10.2. Phân tích và quyết định

Data steward tìm thấy BP01 từ định danh và dữ liệu tên/địa chỉ. Kết luận phù hợp là không tạo thêm danh tính chung BP02 cho cùng thực thể; chuyển CR01 sang mở rộng BP01 cho C200/O200, sau khi các bên xác nhận dữ liệu theo phạm vi.

Quyết định cần lưu:

- CR01 tham chiếu BP01 và kết quả kiểm tra ứng viên.
- Lý do là cùng thực thể, không chỉ tên viết gần giống.
- Các trường chung giữ nguyên hoặc sửa riêng theo bằng chứng.
- Các trường của C200/O200 được tạo mới hoặc xác nhận đầy đủ.
- Người duyệt và nội dung cụ thể được chấp nhận.

Không sao chép máy móc mọi dữ liệu C100 sang C200. Điều kiện thanh toán, tài khoản tổng hợp hoặc các dữ liệu tổ chức có thể cần quyết định riêng theo mô hình.

### 10.3. Kiểm chứng sau activation

Tạo một ca mua mẫu tại C200/O200/P200 theo phạm vi được giao:

- Vật tư nhập kho 10 chiếc, giá 200.000 VND/chiếc.
- Dùng BP01 với vai trò nhà cung cấp phù hợp.
- Nhận và lập hóa đơn đủ 10 chiếc.
- Không thuế, phí, ngoại tệ, chênh lệch giá hoặc nghiệp vụ khác; giá trị nhận bằng lượng nhân giá.
- Chưa thanh toán.

Kết quả mong đợi trong mô hình:

```text
Giá trị nhận = 10 × 200.000 = 2.000.000 VND.
Nhận: Nợ hàng tồn 2.000.000; Có GR/IR 2.000.000.
Hóa đơn: Nợ GR/IR 2.000.000; Có phải trả BP01 tại C200 2.000.000.
GR/IR của chuỗi = 0.
```

Mục tiêu là chứng minh dữ liệu mở rộng có thể sử dụng tại đúng C200, công nợ đúng đối tác và truy được về CR01. Số hiệu tài khoản theo thiết kế; không tự ghi bút toán trực tiếp từ bài này.

Phần dữ liệu C100 phải giữ hành vi theo yêu cầu đã chốt. Kiểm thử hồi quy phù hợp nếu thay đổi thuộc tính chung hoặc một phần có thể ảnh hưởng C100.

## 11. Tình huống vật tư: tương tự chưa phải trùng

Một kho có VT01 “Ốc M8, cấp vật liệu A, chiều dài 20 mm”. Yêu cầu mới ghi “Ốc M8 20”, nhưng tài liệu kỹ thuật cho thấy cấp vật liệu B. Hai vật tư có cùng kích thước và tên gần nhau, nhưng không đủ điều kiện kết luận trùng.

Data steward cần làm rõ cấp vật liệu, tiêu chuẩn và khả năng thay thế với bộ phận kỹ thuật cùng người sử dụng. Nếu B là một đối tượng cần quản lý riêng theo chính sách, cho phép mã riêng và lưu lý do từ chối kết quả so khớp. Nếu người yêu cầu ghi nhầm còn hàng thực tế đúng VT01, dùng bản ghi đã có hoặc mở rộng phạm vi.

Không dùng giá bằng nhau làm tiêu chí quyết định. Giá thương mại có thể thay đổi mà danh tính vật tư giữ nguyên; vật tư khác nhau cũng có thể có cùng giá.

Một lần từ chối cảnh báo trùng hợp lệ cần được giữ làm bằng chứng và dùng để cải thiện kiểm tra, nếu công cụ hỗ trợ. Không tự tắt toàn bộ duplicate check chỉ vì gặp một cặp báo nhầm.

## 12. Xử lý các bản ghi trùng đã có giao dịch

Phát hiện hai mã đang hoạt động cho cùng đối tượng là một bài xử lý khác với ngăn tạo mới.

Trước quyết định, lập danh sách:

- Dữ liệu chung và theo tổ chức của từng mã.
- Tồn, số dư, khoản mở, đơn đang xử lý và lịch sử liên quan.
- Hệ thống ngoài đang tham chiếu mỗi mã.
- Mã được giữ theo từng hệ thống và liên kết mã nguồn/đích.
- Quy tắc chọn giá trị tốt nhất cho từng thuộc tính.
- Cách ngừng tạo giao dịch mới vào mã sẽ loại khỏi sử dụng.
- Cách tiếp tục hoặc kết thúc chứng từ đang mở và tra cứu lịch sử.

Không chọn bản ghi có ngày cập nhật mới nhất cho mọi trường. Một trường vừa được nhập sai vẫn là mới nhất. Quy tắc có thể dựa vào nguồn có thẩm quyền, kiểm chứng và thời điểm cho từng nhóm dữ liệu.

SAP mô tả quy trình consolidation gồm so khớp, xem xét nhóm trùng, tính bản ghi tốt nhất, validation và activation. Có các chiến lược xử lý khác nhau, vì vậy không đồng nhất consolidation với việc xóa mọi bản ghi cũ. [Nguồn: SAP Learning — Consolidation in Master Data Governance](https://learning.sap.com/courses/sap-master-data-governance-on-sap-s-4hana/explaining-consolidation-in-master-data-governance).

### Ví dụ công nợ bị phân tán

Giả sử NCC-A và NCC-B đã được xác nhận là cùng thực thể; C100 có phải trả mở 12.000.000 VND trên NCC-A và 8.000.000 VND trên NCC-B. Tổng nghĩa vụ trong phạm vi là 20.000.000 VND.

Chọn NCC-A làm mã dùng cho giao dịch mới không làm tự biến 8.000.000 VND của NCC-B thành khoản trên NCC-A. Cần phương án xử lý khoản mở được kế toán xác nhận và công cụ hỗ trợ. Trong mọi trường hợp, phải bảo toàn nghĩa vụ 20.000.000 VND cùng khả năng truy vết, trừ khi có nghiệp vụ hợp lệ khác làm thay đổi số tiền.

Không tự ghi một khoản 20.000.000 VND mới lên NCC-A rồi để hai khoản cũ vẫn mở, vì sẽ ghi trùng nghĩa vụ. Không xóa lịch sử để báo cáo chỉ còn một dòng.

## 13. Các quy tắc nghiệp vụ cần viết thành đặc tả

Một bộ quy tắc giả định:

| Mã | Quy tắc mục tiêu | Bằng chứng |
|---|---|---|
| R01 | Tìm dữ liệu hiện có trước khi gửi yêu cầu tạo mới | Khóa tìm, ứng viên và thời điểm |
| R02 | Kiểm dữ liệu bắt buộc theo loại yêu cầu và tổ chức | Danh sách lỗi theo trường/phạm vi |
| R03 | Ứng viên trùng chưa được xử lý thì chưa đi tiếp tuyến cho phép activation | Quyết định match và trạng thái |
| R04 | Người tạo không tự duyệt nếu chính sách yêu cầu độc lập | Danh tính và quyền hiệu lực |
| R05 | Thay đổi nhóm trường trọng yếu sau duyệt phải duyệt lại đúng phạm vi | Trước/sau và lịch sử trạng thái |
| R06 | Kiểm lại trùng/xung đột trước activation | Kết quả trên dữ liệu hiện hành |
| R07 | Chỉ báo hoàn tất nguồn khi ghi dữ liệu có hiệu lực thành công | Bản ghi active và khóa yêu cầu |
| R08 | Hoàn tất phân phối khi hệ thống đích xác nhận đúng phiên bản dữ liệu | Thông điệp, khóa đích và trạng thái |
| R09 | Gửi lại yêu cầu/sự kiện đã xử lý không tạo thêm bản ghi trái thiết kế | Ca gửi lại và kết quả |
| R10 | Ngoại lệ phải có lý do, phạm vi và người quyết định | Hồ sơ quyết định có thể truy vết |

Không nhất thiết triển khai tất cả bằng cùng một workflow. Điều quan trọng là có nơi thực hiện, người chịu trách nhiệm và bằng chứng đáp ứng từng quy tắc.

## 14. Bộ kiểm thử có ý nghĩa

| Ca | Dữ liệu hoặc hành động | Kết quả cần kiểm chứng |
|---|---|---|
| T01 | Tạo mới thực sự, đủ dữ liệu và không có ứng viên | Đi qua đúng kiểm tra/duyệt, activation tạo đúng một bản ghi |
| T02 | Tên khác cách viết, cùng thực thể đã xác nhận | Tìm được ứng viên; dùng/mở rộng mã cũ theo quyết định |
| T03 | Tên giống nhưng thực thể khác | Không gộp sai; có quyết định và lý do |
| T04 | Thiếu dữ liệu bắt buộc cho một tổ chức | Chỉ rõ phần thiếu; chưa được kích hoạt sai phạm vi |
| T05 | Người tạo tự duyệt trái chính sách | Không thực hiện được quyết định không hợp lệ |
| T06 | Sửa trường trọng yếu sau duyệt | Trả lại bước kiểm tra/duyệt phù hợp |
| T07 | Hai yêu cầu đồng thời cùng thực thể | Không tạo hai mã active trái chính sách |
| T08 | Dữ liệu active đổi trong lúc yêu cầu chờ | Nhận diện xung đột; không ghi đè im lặng |
| T09 | Đã duyệt nhưng activation lỗi | Giữ đúng trạng thái lỗi, chưa thông báo dữ liệu đã sẵn sàng |
| T10 | Nguồn thành công, một đích lỗi | Phân biệt trạng thái từng đích và trách nhiệm xử lý |
| T11 | Gửi lại cùng sự kiện | Không tạo trùng; tìm được kết quả đã xử lý |
| T12 | Bản ghi trùng đang có khoản mở | Bảo toàn số dư, xử lý giao dịch theo phương án và giữ liên kết lịch sử |

Dữ liệu thử phải phù hợp môi trường đào tạo. Không thay thông tin thanh toán hoặc chặn một đối tác đang vận hành chỉ để kiểm tuyến duyệt.

Nếu ca bị dừng do quyền hoặc cấu hình không liên quan, ghi điều kiện chặn; không đánh dấu chính sách dữ liệu đã được chứng minh chỉ vì có thông báo lỗi.

## 15. Theo dõi vận hành và chất lượng

Chọn chỉ tiêu có định nghĩa rõ để điều chỉnh quy trình:

| Chỉ tiêu | Cách định nghĩa cần chốt |
|---|---|
| Thời gian xử lý | Từ gửi đủ dữ liệu đến nguồn active hay đến mọi đích sẵn sàng? Có tách thời gian chờ bổ sung không? |
| Tỷ lệ trả lại | Trả lại vì thiếu bằng chứng, sai tổ chức, dữ liệu trùng hay nguyên nhân khác? |
| Kết quả kiểm trùng | Bao nhiêu ứng viên được xác nhận trùng, bao nhiêu báo nhầm và bỏ sót trong mẫu kiểm? |
| Lỗi activation/phân phối | Theo đối tượng, nguyên nhân, đích và thời gian tồn lỗi |
| Ngoại lệ | Loại, người quyết định, lý do và các ngoại lệ cần xem lại |
| Dữ liệu chưa có chủ sở hữu | Bản ghi/nhóm thuộc tính nào chưa rõ người chịu trách nhiệm? |

Không đặt mục tiêu “không có cảnh báo trùng” vì mục tiêu đó có thể đạt bằng cách tắt kiểm tra. Cũng không coi duyệt nhanh là tốt nếu dữ liệu thường xuyên phải sửa sau khi dùng.

Định kỳ xem nhóm lỗi và quyết định để cập nhật biểu mẫu, quy tắc chuẩn hóa, hướng dẫn người yêu cầu hoặc cách phân công. Thay ngưỡng matching cần dữ liệu kiểm chứng cùng đánh giá tác động đến cả báo nhầm và bỏ sót.

## 16. Bài tập tự đối chiếu

Doanh nghiệp có vật tư VT10 tại P100. Một nhóm xin tạo “VT10-Mới” vì cần dùng cùng hàng tại P200. Mô tả, đặc tính kỹ thuật và đơn vị đều được xác nhận giống VT10. Chính sách cho phép dùng cùng mã ở nhiều plant, nhưng P200 cần dữ liệu mua, kho, kế toán và kế hoạch riêng.

Cùng lúc, hai yêu cầu CR21 và CR22 xin tạo một nhà cung cấp với cùng định danh đã xác nhận, khác cách viết tên. Cả hai chưa active khi gửi. Sau đó CR21 đã được duyệt, nhưng có người sửa thêm điều kiện thanh toán trước activation.

Hãy trả lời trước khi xem đối chiếu:

1. Yêu cầu vật tư nên được xem là tạo mới hay mở rộng trong bộ giả định?
2. Dữ liệu P100 có được sao chép nguyên sang P200 không?
3. Kiểm active một lần khi gửi có đủ ngăn CR21/CR22 tạo trùng không?
4. CR21 có thể tiếp tục dùng quyết định duyệt cũ sau thay đổi điều kiện thanh toán không?
5. Nếu activation thất bại, người dùng có thể bắt đầu mua với mã mới chỉ vì yêu cầu đã duyệt không?

### Tự đối chiếu

Yêu cầu vật tư phù hợp nhánh mở rộng VT10 sang P200 theo chính sách giả định. Cần xác nhận từng nhóm dữ liệu P200, không sao chép giá, tài khoản, kế hoạch hoặc thuộc tính plant mà chưa rà soát.

Kiểm active một lần không đủ cho hai yêu cầu đồng thời. Cần cơ chế nhận diện yêu cầu đang xử lý và/hoặc kiểm tra lại trước activation để không tạo hai danh tính trái chính sách.

Thay điều kiện thanh toán là thay đổi nội dung cần được đánh giá theo quy tắc phê duyệt. Nếu thuộc nhóm yêu cầu duyệt lại, phải quay về đúng bước; quyết định trước chỉ bao phủ dữ liệu đã trình lúc đó.

Activation thất bại nghĩa là chưa có bằng chứng dữ liệu mới đã có hiệu lực. Cần xử lý lỗi và xác nhận bản ghi nguồn/đích trước sử dụng theo quy trình, không suy từ trạng thái đã duyệt.

## 17. Tiêu chí thiết kế hoàn tất

Quy trình đủ rõ khi mỗi loại yêu cầu có dữ liệu đầu vào, người chịu trách nhiệm, điều kiện kiểm tra, tuyến quyết định và bằng chứng kết thúc. Kiểm soát trùng cần phân biệt thực thể với phạm vi mở rộng, xử lý cả dữ liệu đang hoạt động và yêu cầu đang chờ, đồng thời giữ được lý do cho các ngoại lệ.

Sau activation, cần kiểm chứng dữ liệu sử dụng được trong đúng giao dịch và tổ chức, không chỉ đã lưu thành công. Nhờ nối quản trị dữ liệu với chứng từ, tồn kho, công nợ và chi phí, functional có thể chứng minh thay đổi đã giải quyết nhu cầu mà không tạo thêm sai lệch cho các phân hệ liên quan.