# Ghi nhận giá trị trước sau, lý do thay đổi và ảnh hưởng dự kiến

## 1. Một thay đổi cấu hình phải đọc lại và giải thích được

Ghi “đã sửa cấu hình” hoặc đính kèm một ảnh màn hình sau khi lưu không đủ để bàn giao. Người nhận cần biết đối tượng nào đã đổi, ở phạm vi nào, giá trị trước là gì, giá trị mới có nghĩa gì, vì sao chọn nó và quy trình nào dự kiến bị ảnh hưởng.

**Hồ sơ thay đổi cấu hình** nối yêu cầu nghiệp vụ với chênh lệch thiết lập và bằng chứng kiểm chứng. Hồ sơ không cần dài theo một mẫu cố định, nhưng phải đủ để người khác tái hiện trạng thái, đánh giá tác động và xác nhận kết quả.

Trong **SAP_FUNCTIONAL**, thay đổi có thể đi qua tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Một giá trị thay đổi trong một hoạt động có thể ảnh hưởng dữ liệu được đề xuất cho nhiều chứng từ hoặc nhiều đơn vị tổ chức. Vì vậy, cần ghi cả phạm vi trực tiếp và các phụ thuộc xuyên phân hệ.

Sau bài này, người học có thể:

- Ghi chênh lệch theo khóa cấu hình đủ ngữ cảnh.
- Phân biệt giá trị dự kiến với giá trị thực tế sau lưu và sau chuyển môi trường.
- Viết lý do nghiệp vụ gắn với quy tắc có thể kiểm thử.
- Dự kiến ảnh hưởng tới dữ liệu, chứng từ và vận hành.
- Chọn bằng chứng và lưu giới hạn một cách trung thực.

## 2. Tách năm thành phần của hồ sơ

| Thành phần | Câu hỏi cần trả lời |
|---|---|
| Định danh thay đổi | Đang đổi đối tượng, khóa và trường nào trong hệ thống nào? |
| Giá trị trước | Trạng thái đã đọc và xác nhận trước khi thực hiện là gì? |
| Giá trị sau | Dự kiến đổi thành gì, thực tế sau lưu và tại đích ra sao? |
| Lý do | Vấn đề nghiệp vụ nào cần giải quyết, căn cứ và quyết định là gì? |
| Ảnh hưởng và kiểm chứng | Điều gì dự kiến thay đổi, trên phạm vi nào và bằng chứng nào sẽ xác nhận? |

Các thành phần bổ sung cho nhau. Một transport ID có thể hỗ trợ truy vết kỹ thuật nhưng không tự giải thích lý do. Một yêu cầu nghiệp vụ rõ không thay cho bảng giá trị thực tế. Một ca kiểm thử đạt không tự chứng minh đúng gói thay đổi đã đến môi trường đích.

## 3. Định danh đối tượng trước khi chụp giá trị

### 3.1. Ghi đúng môi trường và công cụ

Tối thiểu nên có:

- Sản phẩm, edition và release hoặc mức phần mềm liên quan.
- Hệ thống và môi trường; client, tenant hoặc workspace khi có ý nghĩa.
- Tên và mã hoạt động cấu hình nếu công cụ cung cấp.
- Khóa tổ chức hoặc khóa kỹ thuật của đối tượng.
- Trường, nhãn và giá trị mã cần thay đổi.
- Mã yêu cầu hoặc quyết định nghiệp vụ liên quan.

Không chỉ ghi một đường dẫn điều hướng. Các công cụ hoặc release khác nhau có thể hiển thị khác, trong khi đối tượng cần thiết lập vẫn phải được nhận diện rõ.

### 3.2. Khóa đầy đủ giúp tránh so nhầm

Ví dụ, một cấu hình có thể phụ thuộc company code, sales area, loại chứng từ, thủ tục hoặc khóa điều khoản. Nếu chụp đúng trường nhưng khác khóa, ảnh trước và sau không chứng minh một thay đổi hợp lệ.

Cần xác định khóa thật của hoạt động, không tự thêm hoặc bỏ chiều tổ chức. Một mã điều khoản dùng chung có thể không có company code trong khóa định nghĩa; phạm vi sử dụng của nó vẫn có thể bao gồm nhiều company code.

### 3.3. Phân biệt mã với mô tả

Ghi cả mã và ý nghĩa khi cần. Hai mã có mô tả gần giống có thể có quy tắc khác nhau; cùng mã có thể được dịch sang nhãn khác theo ngôn ngữ.

Nếu không biết ý nghĩa giá trị mã, đọc tài liệu hoặc thông tin trường rồi ghi nội dung chưa xác minh. Không thay “không biết” bằng một diễn giải chắc chắn dựa vào vị trí trên danh sách.

## 4. Lấy mốc trước thay đổi đủ tin cậy

### 4.1. Đọc trạng thái thực tế, không dùng trí nhớ

Trước khi sửa, đọc đối tượng tại môi trường nguồn và lưu giá trị cùng thời điểm. Nếu có người khác sửa từ lần trao đổi trước, phải dùng trạng thái hiện tại làm dữ kiện điều tra, không viết lại mốc trước theo bản dự kiến cũ.

Ảnh, bản xuất hoặc bảng ghi giá trị có thể dùng làm bằng chứng nếu có đủ khóa, phạm vi và ngữ cảnh. Không cần ghi toàn bộ màn hình không liên quan; giữ phần giúp xác minh đối tượng và giá trị.

### 4.2. Tách rỗng, bằng 0, không tồn tại và chưa đọc

| Trạng thái | Cách ghi rõ |
|---|---|
| Trường có nhưng để rỗng | Ghi “rỗng” cùng ý nghĩa đã xác nhận của trường |
| Giá trị số bằng 0 | Ghi 0 và đơn vị nếu có |
| Dòng cấu hình chưa tồn tại | Ghi “không có dòng theo khóa đã kiểm tra” |
| Đối tượng có nhưng không đọc được | Ghi nguyên nhân như thiếu quyền hoặc lỗi truy cập |
| Chưa kiểm tra | Ghi “chưa xác minh”, không giả định rỗng |

Một ô trống trong hồ sơ không cho biết đó là giá trị hệ thống hay thiếu tài liệu. Với dữ liệu số, rỗng và 0 có thể dẫn đến hành vi khác nhau theo thiết kế.

### 4.3. Phân biệt thêm, sửa và xóa

Với mỗi thay đổi, ghi loại thao tác:

- **Thêm:** khóa chưa tồn tại trước, có trạng thái mới sau.
- **Sửa:** cùng khóa, một hoặc nhiều giá trị đổi.
- **Xóa hoặc bỏ gán:** khóa hoặc quan hệ không còn trong phạm vi được kiểm tra.

Khi xóa, phải xét cơ chế kế thừa hoặc giá trị mặc định có thể bắt đầu được dùng. “Không còn dòng riêng” chưa có nghĩa nghiệp vụ không còn quy tắc nào áp dụng.

### 4.4. Đọc cả nguồn và đích khi có chuyển môi trường

Mốc nguồn trước sửa giúp giải thích thay đổi; mốc đích trước chuyển giúp phát hiện khác biệt môi trường. Hai mốc có mục đích khác nhau.

Nếu đích đã có giá trị khác nguồn, không mặc định ghi đè là đúng. Cần xác định đó là lệch cần sửa hay khác biệt được thiết kế theo môi trường. Ghi quyết định trước khi thực hiện bước chuyển tương ứng.

## 5. Ghi giá trị sau theo ba trạng thái

| Trạng thái | Ý nghĩa |
|---|---|
| Sau dự kiến | Giá trị được thiết kế hoặc được quyết định áp dụng |
| Sau tại nguồn đã đọc lại | Giá trị thực tế sau lưu tại nơi xây dựng |
| Sau tại đích đã xác minh | Giá trị thực tế sau triển khai/chuyển tại môi trường cần dùng |

Không đổi tiêu đề “sau dự kiến” thành “đã áp dụng” chỉ vì đã nhập vào màn hình nhưng chưa lưu, chưa đọc lại hoặc chưa chuyển.

Khi nhiều giá trị cùng đổi, mỗi dòng cần có trạng thái và bằng chứng tương ứng. Nếu chỉ một phần thành công, ghi đúng phần đó và các phụ thuộc chưa hoàn tất.

Nếu trong lúc thao tác phát hiện cần sửa thêm một trường, bổ sung vào hồ sơ và đánh giá ảnh hưởng trước khi coi đó là một phần đương nhiên. Tránh để thay đổi thực tế rộng hơn phần người đọc đang đánh giá.

## 6. Viết lý do thay đổi bằng ngôn ngữ nghiệp vụ

### 6.1. Một lý do hữu ích có ba phần

1. Vấn đề hoặc yêu cầu cụ thể.
2. Quy tắc mục tiêu và căn cứ quyết định.
3. Vì sao thay đổi cấu hình này phù hợp với quy tắc đó.

Ví dụ chưa đủ: “Đổi theo yêu cầu người dùng.”

Ví dụ rõ hơn: “Quy trình hóa đơn trực tiếp của nhóm thử nghiệm cần đề xuất ngày cơ sở từ ngày ghi nhận. Thiết lập hiện tại đề xuất theo ngày chứng từ, làm hạn thuần sớm hơn 5 ngày trong ca mẫu. Đổi quy tắc đề xuất của khóa điều khoản được giao, giữ số ngày net 30 và kiểm tra lại các đường sử dụng.”

Lý do không nên hứa nhiều hơn thay đổi có thể làm. Đổi quy tắc đề xuất không tự chứng minh mọi hóa đơn cũ được cập nhật hoặc mọi bước sau dùng cùng giá trị.

### 6.2. Phân biệt yêu cầu, giả định và quyết định

| Loại nội dung | Ví dụ |
|---|---|
| Yêu cầu | Ngày cơ sở mặc định phải phù hợp chính sách của quy trình |
| Giả định cần kiểm tra | Không có luồng nào khác đang dùng khóa điều khoản này |
| Quyết định | Chọn sửa khóa hiện tại hoặc tạo khóa riêng trong phạm vi được hỗ trợ |
| Kết quả thực tế | Ca thử mới đề xuất đúng ngày sau khi lưu |

Một giả định không trở thành quyết định chỉ vì được ghi trong mô tả thay đổi. Cần xác nhận nguồn và người có thẩm quyền với nội dung đó.

### 6.3. Lý do cần giải thích lựa chọn phạm vi

Nếu cùng khóa đang dùng rộng, sửa nó có thể ảnh hưởng nhiều nghiệp vụ. Cần cân nhắc sửa dùng chung hay thiết lập riêng khi sản phẩm hỗ trợ và dự án cần tách quy tắc.

Hồ sơ nên ghi kết luận đánh giá này. Không phải mọi thay đổi đều cần nhiều phương án dài; chỉ cần nêu lựa chọn và căn cứ đủ để người tiếp nhận hiểu phạm vi.

## 7. Phân tích ảnh hưởng dự kiến qua chuỗi phụ thuộc

Một giá trị có thể ảnh hưởng rộng hơn màn hình cấu hình.

```mermaid
flowchart LR
    A[Yêu cầu nghiệp vụ] --> B[Giá trị cấu hình]
    B --> C[Dữ liệu hoặc quy tắc xác định]
    C --> D[Chứng từ nguồn]
    D --> E[Chứng từ sau và trạng thái]
    E --> F[Bút toán, báo cáo và vận hành]
```

### 7.1. Những chiều ảnh hưởng cần xem xét

| Chiều | Câu hỏi |
|---|---|
| Tổ chức | Company code, plant, sales area hoặc phạm vi nào sử dụng? |
| Chức năng | Mua, bán, kho, sản xuất, FI hay CO nào liên quan? |
| Dữ liệu | Cần thêm dữ liệu chủ, quan hệ hoặc bản ghi điều kiện nào? |
| Chứng từ mới | Quy tắc mới có được lấy khi tạo không? |
| Chứng từ đang mở | Dữ liệu đã sao chép được giữ hay có cơ chế xác định lại? |
| Chứng từ đã ghi nhận | Có cần sửa hoặc đảo riêng không; có giữ lịch sử không? |
| Tiền và lượng | Có đổi giá trị, tiền tệ, đơn vị, ngày hoặc số lượng không? |
| Quyền và tích hợp | Vai trò, giao diện, tác vụ hoặc hệ thống ngoài nào bị ảnh hưởng? |
| Vận hành | Cách hỗ trợ, báo cáo, lịch xử lý hoặc hướng dẫn người dùng có đổi không? |

Chỉ ghi những chiều có liên quan và nêu căn cứ khi xác nhận không ảnh hưởng. Một câu “không ảnh hưởng phân hệ khác” không đủ nếu chưa biết khóa dùng ở đâu.

### 7.2. Phân biệt trực tiếp, phụ thuộc và chưa xác minh

Ví dụ:

- Trực tiếp: giá trị đề xuất của một trường khi tạo chứng từ mới.
- Phụ thuộc: ngày đến hạn thay đổi nếu giá trị đề xuất được dùng và điều khoản không bị thay thế.
- Chưa xác minh: luồng mua tham chiếu đơn có lấy lại cùng quy tắc hay giữ dữ liệu nguồn.

Phân loại này giúp chọn kiểm thử. Không đưa phần chưa xác minh vào danh sách kết quả đã đạt.

### 7.3. Thời điểm áp dụng cần được mô tả riêng

Một cấu hình không có trường hiệu lực theo ngày có thể bắt đầu ảnh hưởng sau khi được lưu/triển khai trong ngữ cảnh tương ứng. Ghi ngày dự kiến có hiệu lực trong hồ sơ không tự tạo một cơ chế tự động kích hoạt tại ngày đó.

Nếu cần áp dụng từ một thời điểm, phải xác định công cụ hoặc kế hoạch triển khai thực hiện điều đó và bằng chứng sau thực hiện.

## 8. Lịch sử hệ thống và gói chuyển không thay thế hồ sơ nghiệp vụ

### 8.1. Transport ghi điều gì?

Trong mô hình CTS/Transport Organizer tương ứng, yêu cầu chuyển ghi các đối tượng hoặc khóa liên quan theo cơ chế hệ thống. Tài liệu SAP phân biệt các loại ghi nhận customizing và repository; điều kiện client và loại đối tượng ảnh hưởng cách ghi nhận. [SAP Help — Change Recording in Customizing](https://help.sap.com/docs/SAP_NETWEAVER_AS_ABAP_FOR_SOH_740/4a368c163b08418890a406d413933ba7/5738e0c74eb711d182bf0000e829fbfe.html?version=7.40.15).

Không mặc định có transport là đã giữ đầy đủ bản trước/sau ở mức trường. Một khóa đối tượng trong danh sách gói chưa giải thích giá trị và lý do.

SAP Learning nêu transport requests ghi khóa của các mục customizing, còn việc xem trạng thái trước/sau cần cơ chế logging phù hợp. [SAP Learning — Transport Requests for Customizing](https://learning.sap.com/courses/technical-implementation-and-operation-ii-of-sap-s-4hana-and-sap-business-suite/transport-requests-for-customizing-1).

### 8.2. Log cũng có điều kiện và giới hạn

Có thể có lịch sử thay đổi ứng dụng, logging customizing hoặc dấu vết khác tùy đối tượng và môi trường. Việc không thấy log không tự chứng minh chưa ai sửa; trước hết cần kiểm tra khả năng và điều kiện ghi log.

Đối với table logging của hệ thống ABAP tương ứng, SAP mô tả các điều kiện kỹ thuật để việc ghi nhận hoạt động. Functional không nên mặc định mọi bảng đều được ghi lịch sử đầy đủ, hoặc tự thay thiết lập logging dùng chung chỉ để hoàn thiện một bài thực hành. [SAP Help — Table Logging](https://help.sap.com/docs/SUPPORT_CONTENT/abap/3353524292.html).

Trong Public Edition hoặc các công cụ cloud, dùng khả năng lịch sử, trạng thái triển khai và xuất bằng chứng được cung cấp cho môi trường đó. Không áp nguyên transaction kỹ thuật của môi trường khác.

### 8.3. Nguồn có thể tiếp tục thay đổi sau ảnh chụp

Nếu người khác sửa cùng khóa sau khi bạn lưu bằng chứng, gói triển khai có thể không còn tương ứng với mô tả ban đầu tùy cơ chế đóng gói/xuất của công cụ. Cần kiểm soát phiên bản hoặc mốc trạng thái thực tế được đưa đi và đọc lại khi có thay đổi mới.

Không coi một ảnh chụp cũ là bằng chứng cho mọi lần xuất hoặc nhập về sau. Gắn bằng chứng với mã thay đổi, phiên bản/gói và thời điểm tương ứng.

## 9. Tình huống thực hành: đổi quy tắc đề xuất ngày cơ sở

### 9.1. Dữ kiện và giới hạn

Dự án học tập có khóa điều khoản thanh toán giả định **ZN30**, đã được phân bổ cho bài. Cấu hình hiện tại đề xuất baseline date theo **ngày chứng từ**. Quy tắc mới của ca hóa đơn FI trực tiếp cần đề xuất theo **ngày ghi nhận**, giữ thời hạn thuần 30 ngày.

Dữ kiện giữ nguyên:

- Không chiết khấu thanh toán.
- Không ngày cố định, không thêm tháng, không day-limit hoặc trả góp trong ca.
- Không có cơ chế khác ghi đè hoặc sao chép baseline date cho hai ca FI trực tiếp được thử.
- Người dùng không nhập tay baseline date trước bước đề xuất.
- Số tiền hóa đơn thử 1.200.000 VND, không thuế hoặc phí.
- Ngày chứng từ 2026-12-05; ngày ghi nhận 2026-12-10.
- Tính 30 ngày dương lịch từ baseline date, không có điều chỉnh lịch trong phép tính hạn.

Mã ZN30 là dữ kiện minh họa, không khẳng định nó có sẵn trong SAP. Công cụ và trường thực tế cần được xác định theo hệ thống học tập. Tất cả phép thử dùng dữ liệu riêng; hai ca trước/sau không cộng thành một khoản phải trả chung của bài.

### 9.2. Bảng giá trị trước và sau

| Thuộc tính theo khóa ZN30 | Trước đã đọc | Sau dự kiến | Sau nguồn đọc lại | Sau đích |
|---|---|---|---|---|
| Quy tắc đề xuất baseline date | Ngày chứng từ | Ngày ghi nhận | Ghi kết quả thật sau lưu | Ghi kết quả thật sau chuyển |
| Số ngày đến hạn thuần | 30 ngày | 30 ngày | Kiểm tra giữ 30 | Kiểm tra giữ 30 |
| Chiết khấu thanh toán | Không có theo dữ kiện | Giữ nguyên | Kiểm tra | Kiểm tra |
| Ngày cố định/tháng thêm | Không áp dụng trong ca | Giữ nguyên | Kiểm tra | Kiểm tra |

Các cột cuối là chỗ người học hoàn thiện bằng dữ liệu thật, không phải khẳng định tác giả đã cấu hình một hệ thống. Cần lưu mã giá trị của trường nếu công cụ hiển thị mã bên cạnh nhãn.

### 9.3. Lý do thay đổi đủ cụ thể

Có thể ghi:

> Ca hóa đơn FI trực tiếp được giao cần dùng ngày ghi nhận làm ngày cơ sở mặc định theo quyết định nghiệp vụ của bài. Quy tắc hiện tại lấy ngày chứng từ, khiến ca mẫu có hạn thuần sớm hơn 5 ngày. Đổi quy tắc đề xuất của ZN30, giữ net 30 và kiểm tra phạm vi sử dụng để không ảnh hưởng ngoài thiết kế.

Đây là nội dung mô tả giả định của bài, không phải chính sách kế toán chung hoặc lời khuyên áp dụng cho mọi doanh nghiệp.

### 9.4. Kết quả mong đợi trước và sau

| Ca độc lập | Baseline date được đề xuất | Cách tính | Hạn thuần |
|---|---|---|---|
| Trước thay đổi | 2026-12-05 | Cộng 30 ngày | 2027-01-04 |
| Sau thay đổi | 2026-12-10 | Cộng 30 ngày | 2027-01-09 |

```text
Chênh baseline date = 5 ngày
Chênh hạn thuần = 5 ngày
Số tiền hóa đơn của từng ca = 1.200.000 VND, không đổi theo giả định
```

Thay đổi trực tiếp là ngày được đề xuất. Hạn thuần đổi vì sử dụng ngày đó và giữ net 30. Số tiền không đổi trong ca này; không suy ra rằng mọi thay đổi điều khoản ở mọi quy trình đều không có tác động giá trị, vì các điều khoản khác có thể liên quan chiết khấu.

### 9.5. Ảnh hưởng dự kiến và giới hạn

| Nội dung | Đánh giá trong bài |
|---|---|
| Hóa đơn FI trực tiếp tạo mới với điều kiện đã cho | Cần đề xuất ngày ghi nhận và tính hạn 2027-01-09 |
| Khoản mục của hóa đơn đã tạo trước thay đổi | Phải đọc lại; không mặc định tự chuyển baseline date |
| Chứng từ mua hoặc bán tham chiếu nguồn | Chưa kết luận; cần xem đường sao chép và dữ liệu thực tế |
| Khóa điều khoản khác | Chọn ca hồi quy đại diện nếu dùng chung cơ chế liên quan |
| Dự báo tiền và danh sách đến hạn | Có thể thay đổi theo ngày hạn mới; kiểm tra báo cáo đúng kỳ |
| Thanh toán thực tế | Vẫn phụ thuộc trạng thái, phương thức, ngân hàng, quyền và quy trình |

Nếu phát hiện ZN30 đang dùng cho nhiều phạm vi với chính sách khác, phải cập nhật quyết định thiết kế về phạm vi trước khi coi sửa dùng chung là giải pháp phù hợp.

## 10. Quy trình thực hiện hồ sơ cho tình huống

### Trước sửa

1. Mở đúng hoạt động, khóa ZN30 và môi trường được giao.
2. Lưu giá trị hiện tại của các trường trong bảng, cùng khóa và thời điểm.
3. Xác nhận nguồn yêu cầu, quy tắc mục tiêu và phạm vi sử dụng đã biết.
4. Lưu một ca trước hoặc bằng chứng tái hiện đúng điều kiện nếu bài yêu cầu.
5. Kiểm tra đích và phụ thuộc nếu thay đổi sẽ được chuyển.

### Khi sửa

1. Chỉ đổi trường được quyết định; giữ các trường khác theo thiết kế.
2. Ghi người thực hiện và tham chiếu gói thay đổi theo công cụ.
3. Lưu, thoát chế độ sửa phù hợp rồi đọc lại giá trị.
4. Đối chiếu với bảng dự kiến, ghi mọi chênh lệch ngoài ý định.

### Sau sửa và sau chuyển

1. Chạy ca mới độc lập với dữ kiện đã cho, kiểm tra baseline date và hạn.
2. Đọc lại chứng từ trước thay đổi và ghi hành vi thực tế.
3. Thực hiện ca hồi quy theo vùng ảnh hưởng đã xác định.
4. Sau chuyển, đọc cấu hình tại đích và kiểm tra nghiệp vụ phù hợp tại đó.
5. Hoàn thiện trạng thái, bằng chứng, giới hạn và việc còn mở.

Lưu số chứng từ thử và đánh dấu trước/sau rõ ràng. Không dùng thao tác tạo lại hai lần cùng một nghĩa vụ thật làm cách so sánh trong môi trường vận hành.

## 11. Bộ kiểm thử nên gắn với giả thuyết ảnh hưởng

| Mã | Tình huống | Điều cần chứng minh |
|---|---|---|
| CHG-01 | Ca trước dùng ngày chứng từ khác ngày ghi nhận | Tái hiện baseline và hạn trước theo dữ kiện |
| CHG-02 | Ca mới sau thay đổi, cùng điều kiện | Baseline 2026-12-10 và hạn 2027-01-09 |
| CHG-03 | Đọc lại ca trước | Ghi hành vi thực tế, không suy tự cập nhật |
| CHG-04 | Người dùng nhập ngày cơ sở theo quyền trong ca được phép | Hiểu giới hạn của quy tắc đề xuất; kết quả theo thiết kế |
| CHG-05 | Đường mua/bán có sử dụng cùng khóa nếu thuộc phạm vi | Xác định nguồn dữ liệu và hành vi sao chép hoặc xác định lại |
| CHG-06 | Môi trường đích sau chuyển | Giá trị thật và ca chức năng khớp phiên bản được chuyển |
| CHG-07 | Ca dùng khóa khác trong vùng ảnh hưởng | Hành vi cần giữ vẫn đúng |

Không cần chạy các đường không dùng đối tượng chỉ để tăng số lượng ca. Ngược lại, không bỏ ca chứng từ đang mở khi chính yêu cầu đặt ra xử lý cho chúng.

Kết quả kiểm thử nên có dữ liệu đầu vào, mong đợi, thực tế, tham chiếu và trạng thái. Một câu “test OK” không cho biết đã kiểm tra ngày nào hoặc đối tượng nào.

## 12. Mẫu hồ sơ thay đổi có thể dùng lại

```text
Mã thay đổi:
Yêu cầu hoặc vấn đề:
Mục tiêu nghiệp vụ và người quyết định:
Sản phẩm, edition, release:
Nguồn: hệ thống/client/tenant/workspace:
Đích và phạm vi cần triển khai:
Hoạt động cấu hình, mã nếu có:
Đối tượng, khóa đầy đủ và loại thao tác:
Trường và ý nghĩa:
Giá trị trước đã xác nhận, thời điểm và bằng chứng:
Giá trị sau dự kiến:
Giá trị sau nguồn đọc lại và bằng chứng:
Giá trị đích trước chuyển:
Giá trị sau đích xác minh và bằng chứng:
Lý do chọn phương án/phạm vi:
Đối tượng và quy trình trực tiếp bị ảnh hưởng:
Phụ thuộc, chứng từ đang mở và giả định:
Mốc áp dụng cùng cách triển khai:
Tham chiếu gói/phiên bản hoặc cơ chế chuyển:
Ca kiểm thử, kết quả và chứng từ:
Phương án xử lý khi cần khôi phục:
Giới hạn, việc còn mở và người phụ trách:
Trạng thái bàn giao:
```

Không phải hồ sơ nào cũng cần điền mọi dòng. Đánh dấu không áp dụng có lý do khi cần; không để trống làm người đọc không biết thiếu dữ liệu hay thật sự không liên quan.

Với nhiều dòng cấu hình, phần thông tin chung dùng một lần, còn bảng chênh lệch có một dòng cho mỗi khóa/trường. Cách này giúp người đọc so sánh mà không lặp toàn bộ mô tả.

## 13. Chuẩn bị phương án khôi phục từ mốc trước

Mốc trước là dữ liệu để đánh giá cách khôi phục, không phải chỉ dẫn tự động ghi trả lại mọi giá trị cũ.

Cần xem:

- Sau thay đổi có cấu hình hoặc giao dịch mới nào phụ thuộc không?
- Có người khác sửa cùng đối tượng sau mốc chụp không?
- Trả trường về cũ có khôi phục hành vi mong muốn không?
- Có chứng từ đã lấy dữ liệu mới cần xử lý riêng không?
- Cách chuyển khôi phục và kiểm thử lại là gì?

Trong ví dụ, đưa quy tắc baseline về ngày chứng từ không tự đặt lại ngày trên các hóa đơn đã tạo theo ngày ghi nhận. Cần đối chiếu các chứng từ đó và xử lý theo quyết định nghiệp vụ, không mặc định đảo tất cả hoặc không cần làm gì.

Khôi phục cấu hình và đảo chứng từ là hai công việc khác nhau. Nếu có xử lý phát sinh, ghi riêng tham chiếu để giữ lịch sử thay đổi và tác động.

## 14. Những lỗi làm hồ sơ khó kiểm tra

| Lỗi | Cách sửa |
|---|---|
| Chỉ có ảnh sau | Bổ sung mốc trước có căn cứ hoặc ghi rõ chưa tái dựng được |
| Ảnh trước/sau khác khóa hoặc môi trường | Ghi ngữ cảnh và thu lại bằng chứng cùng đối tượng |
| Ghi “rỗng” cho dữ liệu chưa đọc | Tách chưa xác minh, không tồn tại, rỗng và 0 |
| Mô tả “đã sửa theo yêu cầu” | Nêu quy tắc mục tiêu và tác động cụ thể |
| Có transport nhưng thiếu giá trị | Ghi bảng chênh lệch và liên kết log/bằng chứng phù hợp |
| Ghi giá trị dự kiến như giá trị đã triển khai | Tách dự kiến, nguồn thực tế và đích thực tế |
| Không xem chứng từ đang mở | Đánh giá đường lấy dữ liệu và kiểm thử theo yêu cầu |
| Nêu không ảnh hưởng nhưng không biết nơi sử dụng | Ghi phần đã khảo sát và phần còn mở |
| Thay thêm trường nhưng không cập nhật hồ sơ | Đưa vào chênh lệch, đánh giá tác động và kiểm chứng |
| Dùng trạng thái “đã chuyển” làm “đã nghiệm thu” | Xác minh giá trị và hành vi nghiệp vụ tại đích |

Nếu mất bằng chứng trước, cần nói rõ và tìm nguồn lịch sử đáng tin cậy trong khả năng hệ thống. Không dựng lại ảnh “trước” từ trí nhớ rồi trình bày như đã ghi tại thời điểm đó.

## 15. Bài tập tự kiểm tra

### Đề bài

Giữ tình huống ZN30. Một học viên nộp hồ sơ:

```text
Đã đổi payment terms theo yêu cầu.
Trước: không ghi.
Sau: lấy ngày ghi nhận.
Transport: có.
Ảnh hưởng: không có.
Kiểm thử: đã lưu được cấu hình.
```

Hãy bổ sung những phần còn thiếu và tính kết quả trước/sau cho hóa đơn có ngày chứng từ 2026-12-05, ngày ghi nhận 2026-12-10, net 30, không có điều chỉnh khác. Sau đó nêu cách kiểm tra một hóa đơn đã tạo trước thay đổi và cách xác minh tại đích.

### Gợi ý tự đối chiếu

Cần bổ sung môi trường, edition/release, hoạt động và khóa ZN30, trường thực tế, mốc trước cùng bằng chứng, các trường giữ nguyên, giá trị dự kiến và giá trị sau đọc lại. Lý do phải nêu quy tắc ngày cơ sở mục tiêu, phạm vi được quyết định và căn cứ; ảnh hưởng phải xét hạn thanh toán và các đường dùng chung.

Ca trước có baseline 2026-12-05, hạn thuần 2027-01-04. Ca sau có baseline 2026-12-10, hạn thuần 2027-01-09. Chênh 5 ngày; số tiền từng ca giữ 1.200.000 VND theo giả định.

Với hóa đơn cũ, mở đúng chứng từ, đọc điều khoản, baseline và hạn thực tế. Không kết luận nó tự cập nhật chỉ từ cấu hình hiện tại. Nếu yêu cầu cần đổi chứng từ cũ, xác định cách xử lý được phép và kiểm tra riêng.

Tại đích, cần tham chiếu đúng gói/phiên bản và trạng thái chuyển, đọc giá trị cấu hình thực tế, đối chiếu với bảng rồi chạy ca nghiệp vụ phù hợp. Việc lưu được tại nguồn hoặc có transport ID chưa chứng minh đích đã đúng.

## 16. Tiêu chí hoàn thành hồ sơ

Hồ sơ đủ để bàn giao khi người tiếp nhận xác định được đối tượng và mốc trước/sau, hiểu lý do và phạm vi, biết các giả định còn mở và tra được bằng chứng kiểm thử. Các trạng thái tại nguồn, tại đích và nghiệm thu phải được phân biệt.

Một thay đổi nhỏ có thể chỉ cần vài dòng cùng bảng chênh lệch và ca thử rõ ràng. Điều cần giữ là khả năng giải thích và kiểm chứng tác động từ cấu hình đến dữ liệu, chứng từ và kết quả nghiệp vụ.
