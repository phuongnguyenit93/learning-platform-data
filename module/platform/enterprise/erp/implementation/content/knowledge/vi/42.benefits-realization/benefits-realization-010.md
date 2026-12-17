# Đánh giá mức sử dụng quy trình mới qua nhật ký giao dịch và tỷ lệ quay lại xử lý ngoài ERP

## 1. Mục tiêu đo lường

Sau khi ERP được triển khai, tổ chức cần xác định quy trình mới có thực sự thay thế cách làm cũ hay người dùng vẫn phải quay lại bảng tính, email, giấy tờ hoặc ứng dụng rời để hoàn tất công việc. Nhật ký giao dịch của ERP cung cấp dấu vết về những bước đã diễn ra trên hệ thống. Khi kết hợp với dữ liệu vận hành và bằng chứng về hoạt động ngoài ERP, tổ chức có thể đo mức độ sử dụng quy trình mới và nhận diện điểm mà người dùng rời khỏi luồng chuẩn.

Đo lường này trả lời các câu hỏi:

- Bao nhiêu giao dịch thuộc phạm vi đã được xử lý đầy đủ trên ERP?
- Bao nhiêu giao dịch bắt đầu trên ERP nhưng một hoặc nhiều bước quan trọng được thực hiện ngoài hệ thống?
- Bao nhiêu giao dịch vẫn được xử lý hoàn toàn bằng công cụ cũ hoặc kênh thủ công?
- Người dùng thường rời quy trình ERP ở bước nào, thuộc vai trò và đơn vị nào?
- Sau khi xử lý ngoài ERP, giao dịch có được nhập lại ERP hay bị bỏ lại ở nguồn ngoài?
- Nguyên nhân là do quyền, dữ liệu, hiệu năng, thiết kế quy trình, tích hợp, đào tạo hay chính sách quản lý?
- Việc quay lại công cụ cũ có làm tăng thời gian xử lý, lỗi, nhập trùng, thiếu dấu vết hoặc rủi ro kiểm soát không?

Mục tiêu không phải chỉ đếm số lượt đăng nhập hoặc tìm người dùng có nhiều thao tác ngoài hệ thống. Mục tiêu là xác định quy trình mới đã trở thành cách làm thực tế đến đâu, phần nào còn bị bỏ qua và cần cải thiện điều gì để người dùng có thể hoàn tất công việc trên ERP một cách an toàn.

## 2. Định nghĩa phạm vi và đơn vị đo

Trước khi tính tỷ lệ, phải xác định một giao dịch được tính là gì. Nếu không có đơn vị đo nhất quán, một đơn hàng có nhiều dòng, nhiều lần cập nhật và nhiều bản tin tích hợp có thể bị đếm thành nhiều giao dịch khác nhau.

### 2.1. Chọn đơn vị giao dịch

Đơn vị đo có thể là:

- Một đơn bán hàng hoặc một đơn mua hàng.
- Một phiếu nhập, phiếu xuất hoặc yêu cầu điều chuyển.
- Một khoản phải thu/phải trả hoặc một chứng từ kế toán.
- Một yêu cầu phê duyệt.
- Một hồ sơ nghiệp vụ liên phòng ban có nhiều chứng từ con.

Chọn đơn vị phù hợp với mục tiêu đo. Nếu muốn biết tỷ lệ đơn bán hoàn tất trên ERP, đơn vị đo là đơn bán có mã định danh duy nhất. Nếu muốn đo mức tuân thủ bước phê duyệt, có thể dùng từng yêu cầu phê duyệt. Không trộn đơn hàng, dòng hàng, lần đăng nhập và bản tin API trong cùng một mẫu số.

Mỗi giao dịch cần có một mã định danh nghiệp vụ ổn định. Nếu giao dịch được tạo ở hệ thống nguồn rồi đồng bộ sang ERP, cần có mã tương quan (correlation ID) hoặc quy tắc ánh xạ để nhận ra đó vẫn là cùng một giao dịch.

### 2.2. Xác định tập giao dịch thuộc phạm vi

Tập giao dịch cần đo phải được xác định độc lập với việc giao dịch có xuất hiện trong nhật ký ERP hay không. Nếu chỉ lấy các giao dịch đã có trong ERP làm mẫu số, những giao dịch người dùng xử lý hoàn toàn ngoài hệ thống sẽ biến mất khỏi phép đo và tỷ lệ sử dụng sẽ cao giả tạo.

Nguồn xác định tổng giao dịch có thể là:

- Danh sách đơn phát sinh từ kênh bán hàng hoặc cổng khách hàng.
- Yêu cầu mua được ghi nhận từ bộ phận sử dụng.
- Sổ giao nhận, phiếu vận chuyển hoặc nguồn dữ liệu kho được kiểm soát.
- Danh sách chứng từ tài chính thuộc kỳ.
- Sổ ngoại lệ hoặc biểu mẫu dự phòng đã được phê duyệt.
- Đối chiếu giữa ERP, hệ thống liên quan và kiểm tra mẫu có kiểm soát.

Cần ghi rõ phạm vi công ty, đơn vị, quy trình, loại giao dịch, trạng thái, thời gian và điều kiện loại trừ. Các giao dịch thử, giao dịch hủy hợp lệ trước khi bắt đầu quy trình, giao dịch ngoài phạm vi triển khai và giao dịch tự động không đại diện cho người dùng phải được phân loại riêng.

### 2.3. Xác định cửa sổ quan sát

Giao dịch có thể bắt đầu trong một kỳ nhưng hoàn tất ở kỳ sau. Nếu tính theo tháng tạo đơn mà không xét độ dài chu kỳ, những giao dịch chưa đến hạn hoàn tất có thể bị xem nhầm là không sử dụng ERP.

Có thể dùng hai góc nhìn:

- **Theo kỳ phát sinh (cohort):** nhóm giao dịch theo ngày/tuần/tháng bắt đầu, sau đó theo dõi đến khi hoàn tất hoặc hết cửa sổ quan sát.
- **Theo kỳ sự kiện:** thống kê những sự kiện thực sự diễn ra trong kỳ, ví dụ số đơn được phê duyệt trong tuần.

Với tỷ lệ hoàn tất, cần cho giao dịch đủ thời gian trưởng thành theo SLA hoặc chu kỳ nghiệp vụ. Với chỉ số tồn đọng, có thể đo trạng thái tại một thời điểm chốt. Báo cáo phải ghi rõ đang dùng góc nhìn nào.

## 3. Phân biệt các trạng thái sử dụng

Một tỷ lệ duy nhất không đủ mô tả hành vi. Nên phân loại mỗi giao dịch thuộc phạm vi vào trạng thái có thể giải thích.

| Trạng thái | Định nghĩa | Ý nghĩa |
|---|---|---|
| Hoàn tất trên ERP | Tất cả bước bắt buộc trong phạm vi đo được ghi nhận hợp lệ trên ERP | Quy trình mới được sử dụng đầu-cuối |
| Bắt đầu trên ERP rồi quay lại ngoài ERP | Giao dịch đã bắt đầu trên ERP, nhưng ít nhất một bước nghiệp vụ trọng yếu được thực hiện bằng công cụ ngoài ERP | Có hành vi quay lại cách xử lý ngoài hệ thống |
| Chỉ xử lý ngoài ERP | Giao dịch thuộc phạm vi nhưng không có bằng chứng khởi tạo hoặc xử lý hợp lệ trên ERP | Quy trình mới chưa được dùng cho giao dịch đó |
| Đang xử lý trên ERP | Có hoạt động hợp lệ trên ERP, chưa đến hạn hoàn tất và chưa có bằng chứng rời quy trình | Chưa thể kết luận thành công hay quay lại |
| Bị chặn/chưa hoàn tất | Giao dịch dừng ở một bước, chưa có bằng chứng hoàn tất ngoài ERP | Có thể là lỗi, chờ phê duyệt hoặc thiếu điều kiện |
| Ngoại lệ ngoài ERP được phê duyệt | Xử lý ngoài ERP theo quy trình dự phòng hoặc yêu cầu pháp lý/nghiệp vụ đã được phê duyệt | Cần theo dõi riêng, không tự động coi là né tránh quy trình |

Điểm cần lưu ý là “bị chặn” không đồng nghĩa “quay lại ngoài ERP”. Người dùng có thể chờ dữ liệu, chờ phê duyệt hoặc chờ nhà cung cấp mà không thực hiện bước thay thế bên ngoài. Chỉ ghi nhận quay lại ngoài ERP khi có bằng chứng một bước nghiệp vụ thực sự đã được thực hiện ở nguồn ngoài.

Tương tự, một hệ thống bên ngoài được thiết kế như một phần chính thức của kiến trúc, chẳng hạn cổng ngân hàng, hệ thống vận chuyển hoặc nền tảng hóa đơn điện tử, không mặc nhiên là công cụ cũ. Phải xác định ranh giới quy trình ERP và các tích hợp được phê duyệt trước khi phân loại.

## 4. Thiết kế nhật ký giao dịch để đo quy trình

### 4.1. Các trường dữ liệu cần có

Để dựng lại hành trình giao dịch, nhật ký cần ghi tối thiểu:

| Trường | Mục đích |
|---|---|
| Business transaction ID | Mã giao dịch nghiệp vụ duy nhất |
| Event ID | Mã sự kiện duy nhất |
| Event type | Tạo, gửi, phê duyệt, từ chối, ghi sổ, xuất, nhận, hoàn tất |
| Event timestamp | Thời điểm sự kiện xảy ra |
| Actor ID hoặc mã giả danh | Nhận diện tác nhân theo quyền được phép |
| Role | Vai trò nghiệp vụ thực hiện sự kiện |
| Organization/unit | Công ty, đơn vị, kho hoặc bộ phận |
| Process step | Bước trong quy trình |
| System/source | ERP, hệ thống tích hợp, công cụ dự phòng hoặc nguồn khác |
| Previous/current status | Trạng thái trước và sau sự kiện |
| Correlation/reference ID | Liên kết với chứng từ hoặc thông điệp liên quan |
| Result/reason code | Kết quả, lý do từ chối hoặc mã ngoại lệ |

Cần phân biệt thời điểm tạo sự kiện với thời điểm hệ thống nhận được sự kiện. Khi có tích hợp bất đồng bộ, hai thời điểm có thể lệch nhau. Dữ liệu thời gian phải dùng múi giờ thống nhất hoặc lưu UTC và chuyển đổi nhất quán khi báo cáo.

### 4.2. Các loại sự kiện

Với một đơn bán hàng, chuỗi sự kiện có thể gồm:

~~~text
OrderCreated
  -> CustomerValidated
  -> AvailabilityChecked
  -> OrderSubmitted
  -> OrderApproved
  -> PickingStarted
  -> GoodsIssued
  -> DeliveryConfirmed
  -> OrderCompleted
~~~

Nhật ký cần ghi cả sự kiện thành công và sự kiện thất bại, từ chối, hủy, đảo hoặc thử lại. Nếu chỉ lưu trạng thái cuối cùng, sẽ khó biết giao dịch đã đi qua bước nào hoặc bị dừng ở đâu.

### 4.3. Lưu lịch sử thay đổi

Với các trường quan trọng như khách hàng, nhà cung cấp, kho, mặt hàng, số lượng, đơn vị tính, tài khoản và ngày nghiệp vụ, cần có dấu vết thay đổi theo quyền. Khi một giao dịch bị sửa nhiều lần, báo cáo phải phân biệt:

- Sửa dữ liệu trước khi gửi phê duyệt.
- Sửa sau khi bị từ chối.
- Hủy và tạo lại giao dịch.
- Gửi lại thông điệp tích hợp.
- Điều chỉnh nghiệp vụ có chứng từ.
- Thao tác sửa dữ liệu ngoài quy trình.

Không coi mọi lần cập nhật là một giao dịch mới. Hãy nhóm sự kiện theo mã giao dịch nghiệp vụ và giữ lịch sử để phân tích vòng đời.

### 4.4. Đối chiếu nhật ký với nguồn khác

Nhật ký ERP không thể tự phát hiện mọi hoạt động diễn ra trong bảng tính, email hoặc giấy tờ. Muốn đo tỷ lệ quay lại ngoài ERP, cần kết hợp:

- Nhật ký kiểm toán ERP.
- Nhật ký workflow và tích hợp.
- Sổ giao dịch hoặc báo cáo từ hệ thống liên quan.
- Danh sách biểu mẫu dự phòng được kiểm soát.
- Ticket hỗ trợ và ghi nhận ngoại lệ.
- Kiểm tra mẫu chứng từ, phỏng vấn và quan sát công việc.
- Khai báo hoặc xác nhận của chủ sở hữu quy trình.

Nếu không có nguồn độc lập về tổng giao dịch hoặc hoạt động ngoài ERP, phải công bố rằng tỷ lệ quay lại chỉ là tỷ lệ được quan sát trong các nguồn hiện có, có thể thấp hơn thực tế. Không suy luận “không có sự kiện ngoài ERP” thành “không có xử lý ngoài ERP”.

## 5. Định nghĩa chỉ số và công thức

Định nghĩa chỉ số trước khi thu thập để các đơn vị dùng cùng cách tính.

### 5.1. Tỷ lệ hoàn tất đầu-cuối trên ERP

\[
\text{Tỷ lệ hoàn tất ERP} =
\frac{\text{Số giao dịch hoàn tất đủ bước bắt buộc trên ERP}}
{\text{Tổng giao dịch đủ điều kiện trong phạm vi}}
\times 100\%
\]

Tử số chỉ gồm giao dịch có bằng chứng về các bước bắt buộc. Mẫu số gồm toàn bộ giao dịch đủ điều kiện, kể cả giao dịch được phát hiện qua nguồn ngoài ERP. Nếu giao dịch chưa đến hạn hoàn tất, cần tách thành nhóm đang xử lý thay vì gộp vào giao dịch thất bại.

### 5.2. Tỷ lệ quay lại xử lý ngoài ERP

Đây là chỉ số trọng tâm của bài học:

\[
\text{Tỷ lệ quay lại ngoài ERP} =
\frac{\text{Giao dịch bắt đầu trên ERP rồi có bước nghiệp vụ trọng yếu thực hiện ngoài ERP}}
{\text{Tổng giao dịch đủ điều kiện đã bắt đầu trên ERP}}
\times 100\%
\]

Một giao dịch chỉ được tính một lần trong tử số, dù có nhiều bước ngoài ERP. Mẫu số chỉ gồm giao dịch đã bắt đầu trên ERP trong cùng cohort và đã có đủ cửa sổ quan sát để xác định hành vi. Không dùng số lượng sự kiện làm tử số vì một giao dịch có thể tạo nhiều sự kiện.

Cần công bố rõ bước nào được xem là trọng yếu. Ví dụ, việc trao đổi qua email để làm rõ thông tin có thể chỉ là giao tiếp hỗ trợ; nhưng nếu người dùng phê duyệt đơn, xác nhận xuất kho hoặc duy trì sổ giao dịch chính thức bằng bảng tính thay cho bước ERP thì đó là hoạt động nghiệp vụ ngoài ERP.

### 5.3. Tỷ lệ xử lý hoàn toàn ngoài ERP

\[
\text{Tỷ lệ ngoài ERP hoàn toàn} =
\frac{\text{Giao dịch thuộc phạm vi không có xử lý ERP hợp lệ}}
{\text{Tổng giao dịch đủ điều kiện trong phạm vi}}
\times 100\%
\]

Chỉ số này khác với tỷ lệ quay lại. Nó đo giao dịch chưa từng thực sự đi vào quy trình ERP.

### 5.4. Tỷ lệ nhập song song

\[
\text{Tỷ lệ nhập song song} =
\frac{\text{Giao dịch có bản ghi nghiệp vụ ở cả ERP và công cụ ngoài ERP}}
{\text{Tổng giao dịch đủ điều kiện}}
\times 100\%
\]

Nhập song song có thể xảy ra khi người dùng phải duy trì một bảng theo dõi riêng hoặc ghi lại giao dịch trên hệ thống cũ sau khi đã nhập ERP. Cần xác minh hai bản ghi có cùng mục đích nghiệp vụ hay không; không tính các bản ghi tham chiếu hoặc bản sao báo cáo chỉ đọc là nhập song song.

### 5.5. Tỷ lệ quay lại rồi nhập bù ERP

\[
\text{Tỷ lệ nhập bù sau xử lý ngoài ERP} =
\frac{\text{Giao dịch đã xử lý ngoài ERP rồi được nhập lại ERP}}
{\text{Giao dịch quay lại ngoài ERP}}
\times 100\%
\]

Chỉ số này giúp biết tổ chức có đang giữ được dấu vết cuối cùng trong ERP hay không. Tuy nhiên, nhập bù không tự động có nghĩa là quy trình đã được tuân thủ. Cần xem độ trễ nhập bù, tính chính xác, phê duyệt và nguy cơ ghi nhận trùng.

### 5.6. Tỷ lệ giao dịch bị chặn nhưng chưa quay lại ngoài ERP

\[
\text{Tỷ lệ bị chặn chưa có xử lý ngoài ERP} =
\frac{\text{Giao dịch đã bắt đầu trên ERP, bị chặn và chưa có bằng chứng xử lý ngoài}}
{\text{Tổng giao dịch đủ điều kiện đã bắt đầu trên ERP}}
\times 100\%
\]

Chỉ số này giúp phân biệt ma sát quy trình với hành vi quay lại công cụ cũ. Giao dịch có thể đang chờ phê duyệt, chờ hàng, chờ dữ liệu hoặc chờ bên ngoài. Cần đo tuổi tồn đọng và lý do chờ riêng.

## 6. Phân loại bằng chứng hoạt động ngoài ERP

Không phải mọi dấu vết ngoài ERP đều có cùng độ tin cậy. Nên phân loại bằng chứng để tránh kết luận sai.

| Mức bằng chứng | Ví dụ | Cách sử dụng |
|---|---|---|
| Xác nhận trực tiếp | Sổ dự phòng có mã giao dịch, phiếu xử lý, bản ghi hệ thống cũ được đối chiếu | Có thể tính vào tử số sau khi xác minh phạm vi |
| Bằng chứng liên kết | Ticket ghi rõ mã đơn và bước được xử lý ngoài ERP, email phê duyệt theo quy trình dự phòng | Kiểm tra thêm với chủ sở hữu hoặc chứng từ |
| Dấu hiệu gián tiếp | Tệp bảng tính cập nhật cùng mã đơn, trạng thái ERP đứng lâu rồi xuất hiện bản ghi ngoài | Đưa vào danh sách cần điều tra |
| Chưa đủ bằng chứng | Người dùng nói “có làm bên ngoài” nhưng không xác định giao dịch hoặc bước | Ghi nhận định tính, chưa đưa vào tử số xác nhận |

Không nên sử dụng nội dung email hoặc dữ liệu cá nhân ngoài phạm vi được phép chỉ để tìm hành vi người dùng. Việc thu thập phải theo mục đích, quyền truy cập và chính sách bảo vệ dữ liệu của tổ chức.

Cần có mã lý do cho hoạt động ngoài ERP, ví dụ:

- ERP không khả dụng.
- Thiếu quyền hoặc sai vai trò.
- Dữ liệu chủ không đầy đủ.
- Hiệu năng không đáp ứng.
- Quy trình ERP thiếu bước hoặc không phù hợp.
- Tích hợp với hệ thống liên quan lỗi.
- Người dùng chưa được đào tạo.
- Quản lý yêu cầu tiếp tục dùng công cụ cũ.
- Ngoại lệ đã được phê duyệt.
- Chưa xác định nguyên nhân.

Mã lý do phải được chọn sau khi xác minh. Không mặc định lỗi do người dùng.

## 7. Phân tích hành trình và điểm rời quy trình

### 7.1. Dựng lại hành trình giao dịch

Với từng giao dịch, sắp xếp sự kiện theo thời gian và nhóm theo mã giao dịch. Ví dụ:

~~~text
09:02  ERP: OrderCreated
09:05  ERP: AvailabilityChecked
09:08  ERP: OrderSubmitted
09:10  ERP: ApprovalPending
09:45  External: ApprovalRecordedInSpreadsheet
10:12  ERP: OrderUpdated
10:15  ERP: OrderApproved
~~~

Chuỗi này cho thấy phê duyệt đã được ghi trên bảng tính trước khi trạng thái ERP được cập nhật. Cần xác minh bảng tính có phải công cụ dự phòng được phê duyệt hay là sổ phê duyệt song song. Chỉ sau khi phân loại mới xác định đây là ngoại lệ hợp lệ hay hành vi quay lại ngoài ERP.

### 7.2. Xác định điểm rời quy trình

Tổng hợp giao dịch theo bước cuối cùng được ghi nhận hợp lệ trên ERP trước khi xuất hiện bằng chứng ngoài hệ thống. Ví dụ:

- Rời sau khi tạo đơn.
- Rời tại bước kiểm tra tồn.
- Rời ở bước phê duyệt.
- Rời sau khi xuất kho nhưng trước xác nhận giao.
- Rời tại đối chiếu hóa đơn.
- Rời khi xử lý điều chuyển hoặc nhận hàng.

Tỷ lệ rời ở từng bước giúp xác định nơi cần cải thiện. Nếu nhiều đơn dừng tại kiểm tra tồn, có thể vấn đề nằm ở dữ liệu tồn, quy tắc phân bổ hoặc tích hợp kho. Nếu rời ở bước phê duyệt, cần xem hạn mức, người duyệt, thông báo và thời gian chờ.

### 7.3. Phân tích biến thể quy trình

Các giao dịch có thể đi qua nhiều đường khác nhau. Phân nhóm thành:

- Luồng chuẩn: hoàn tất các bước bắt buộc trên ERP.
- Luồng chuẩn có ngoại lệ được phê duyệt.
- Luồng bắt đầu trên ERP rồi chuyển sang công cụ ngoài.
- Luồng chỉ xử lý ngoài ERP.
- Luồng bị chặn và chưa có kết quả.
- Luồng có sự kiện lặp, đảo hoặc nhập bù.

Không mặc định mọi biến thể đều sai. Một số biến thể là quy trình ngoại lệ hợp lệ; một số phản ánh thiếu cấu hình; số khác cho thấy người dùng đang duy trì cách làm cũ. Chủ sở hữu quy trình cần xác nhận biến thể nào được chấp nhận.

## 8. Phân tích theo vai trò, đơn vị và loại giao dịch

Tỷ lệ toàn doanh nghiệp có thể che khuất điểm rời quy trình ở một vai trò hoặc địa điểm cụ thể. Nên phân tích theo nhiều chiều:

- Vai trò thực hiện bước bị rời.
- Đơn vị, công ty, nhà máy hoặc kho.
- Loại giao dịch và mức độ phức tạp.
- Bước quy trình.
- Ca làm việc hoặc khung thời gian.
- Phiên bản cấu hình hoặc thời điểm phát hành.
- Mã nguyên nhân và trạng thái xử lý.
- Thời gian từ khi bắt đầu đến khi quay lại ngoài ERP.

Bảng ví dụ:

| Đơn vị | Vai trò | Giao dịch bắt đầu trên ERP | Quay lại ngoài ERP | Tỷ lệ quay lại |
|---|---|---:|---:|---:|
| Chi nhánh A | Bán hàng | 120 | 12 | 10% |
| Chi nhánh A | Kho | 80 | 4 | 5% |
| Chi nhánh B | Bán hàng | 90 | 27 | 30% |
| Chi nhánh B | Kho | 70 | 14 | 20% |
| Nhà máy C | Mua hàng | 50 | 5 | 10% |

Số liệu chỉ minh họa. Cần hiển thị cả tử số và mẫu số. Tỷ lệ 30% trên 10 giao dịch có độ tin cậy khác với 30% trên 900 giao dịch.

Nếu một giao dịch đi qua nhiều vai trò, cần xác định vai trò nào thực hiện bước ngoài ERP. Không gán toàn bộ trách nhiệm cho người tạo đơn nếu bước rời xảy ra ở khâu phê duyệt hoặc kho.

## 9. Ví dụ tính toán và diễn giải

Giả sử trong một kỳ đo, nguồn độc lập xác định có 200 giao dịch đủ điều kiện thuộc phạm vi. Sau khi đối chiếu nhật ký ERP và nguồn ngoài, phân loại được:

| Trạng thái | Số giao dịch |
|---|---:|
| Hoàn tất đầu-cuối trên ERP | 150 |
| Bắt đầu trên ERP rồi quay lại ngoài ERP | 30 |
| Bắt đầu trên ERP, đang bị chặn/chưa có bằng chứng xử lý ngoài | 12 |
| Chỉ xử lý ngoài ERP | 8 |
| **Tổng** | **200** |

Tổng giao dịch đã bắt đầu trên ERP là 192 (150 + 30 + 12).

**Tỷ lệ hoàn tất đầu-cuối trên ERP**

150 / 200 × 100% = 75%.

**Tỷ lệ quay lại ngoài ERP trong nhóm đã bắt đầu trên ERP**

30 / 192 × 100% ≈ 15,6%.

**Tỷ lệ chỉ xử lý ngoài ERP**

8 / 200 × 100% = 4%.

**Tỷ lệ bị chặn chưa có bằng chứng xử lý ngoài**

12 / 192 × 100% = 6,25%.

**Tỷ lệ giao dịch có hoạt động ngoài ERP**

(30 + 8) / 200 × 100% = 19%.

Không cộng 15,6%, 4% và 6,25% thành một tỷ lệ vì các chỉ số có mẫu số khác nhau. Cũng không gọi toàn bộ 42 giao dịch chưa hoàn tất trên ERP là “quay lại ngoài ERP”: 12 giao dịch đang bị chặn chưa có bằng chứng đã được xử lý ở ngoài.

Nếu trong 30 giao dịch quay lại ngoài ERP, có 18 giao dịch được nhập bù vào ERP sau đó, tỷ lệ nhập bù là 18/30 = 60%. Cần đo thêm thời gian nhập bù và kiểm tra giao dịch có bị tạo trùng hay không.

### 9.1. Diễn giải quản trị

Kết quả cho thấy 75% giao dịch hoàn tất đầu-cuối trên ERP, trong khi 15,6% giao dịch đã bắt đầu trên ERP có bước nghiệp vụ trọng yếu quay lại ngoài hệ thống. Cần điều tra 30 giao dịch này theo bước, vai trò và nguyên nhân. Tám giao dịch chỉ xử lý ngoài ERP cho thấy một phần nhu cầu chưa đi vào quy trình mới. Mười hai giao dịch đang bị chặn cần được theo dõi theo tuổi tồn đọng và lý do, không kết luận là quay lại công cụ cũ.

Nếu phần lớn 30 giao dịch quay lại ngoài ERP tập trung ở một bước, ưu tiên điều tra bước đó. Nếu chúng phân tán ở nhiều vai trò và đơn vị, có thể cần xem lại thiết kế quy trình, đào tạo hoặc chính sách quản lý rộng hơn.

## 10. Nguyên nhân thường gặp và cách xác minh

| Nhóm nguyên nhân | Dấu hiệu | Cách xác minh |
|---|---|---|
| Quyền truy cập | Người dùng không thể thực hiện bước cần thiết | Đối chiếu vai trò, phạm vi và nhật ký từ chối |
| Dữ liệu chủ | Không tìm thấy khách hàng, vật tư, nhà cung cấp hoặc kho | Kiểm tra trạng thái, khóa và chất lượng dữ liệu |
| Quy trình chưa phù hợp | Người dùng phải bổ sung bước ngoài hệ thống | Quan sát công việc và đối chiếu thiết kế |
| Hiệu năng | Người dùng rời ERP khi xử lý chậm hoặc lỗi thời gian chờ | Đối chiếu thời gian phản hồi theo thời điểm/địa điểm |
| Tích hợp | Trạng thái hai hệ thống không đồng nhất | Kiểm tra correlation ID, hàng đợi và nhật ký hai đầu |
| Đào tạo | Người dùng có quyền nhưng không biết cách xử lý | Quan sát thao tác và kiểm tra năng lực theo vai trò |
| Chính sách quản lý | Quản lý vẫn yêu cầu báo cáo hoặc phê duyệt ngoài ERP | Rà soát KPI, biểu mẫu và chỉ đạo đơn vị |
| Thiết bị/kết nối | Thiết bị tại kho hoặc mạng không ổn định | Kiểm tra theo ca, vị trí và thiết bị |
| Ngoại lệ nghiệp vụ | Có lý do hợp lệ để xử lý tạm ngoài ERP | Kiểm tra phê duyệt, phạm vi và thời hạn ngoại lệ |

### 10.1. Quy trình điều tra

1. Chọn nhóm giao dịch có tỷ lệ quay lại cao hoặc tác động lớn.
2. Xác nhận mẫu số và danh sách giao dịch thuộc phạm vi.
3. Dựng lại chuỗi sự kiện trên ERP.
4. Thu thập bằng chứng ngoài ERP theo quyền và mục đích.
5. Xác định bước đầu tiên mà hai nguồn không còn khớp.
6. Phỏng vấn người thực hiện và chủ quy trình về cách công việc thực tế diễn ra.
7. Phân biệt nguyên nhân gốc với triệu chứng.
8. Xác định hành động, chủ sở hữu, hạn và chỉ số xác minh sau cải thiện.

Không suy đoán động cơ người dùng từ dữ liệu log. Một người dùng có thể quay lại bảng tính vì ERP thiếu quyền, thiếu dữ liệu hoặc không đáp ứng quy trình thực tế.

## 11. Hành động cải thiện và theo dõi sau thay đổi

Mỗi phát hiện cần dẫn đến một hành động có thể kiểm chứng.

| Phát hiện | Hành động | Chỉ số kiểm tra lại |
|---|---|---|
| Quay lại ở bước phê duyệt | Sửa luồng ủy quyền, thông báo và danh sách người duyệt | Tỷ lệ phê duyệt trên ERP, thời gian chờ |
| Quay lại do thiếu dữ liệu chủ | Làm sạch và bổ sung dữ liệu theo quản trị dữ liệu | Tỷ lệ lỗi dữ liệu và giao dịch ngoài ERP |
| Quay lại do chậm hệ thống | Tối ưu hiệu năng và giám sát theo địa điểm | Thời gian phản hồi, tỷ lệ hoàn tất ERP |
| Quay lại do biểu mẫu ngoài | Rà soát trường bắt buộc và khả năng xuất báo cáo | Tỷ lệ nhập song song |
| Quay lại do thiếu kỹ năng | Đào tạo theo vai trò và thực hành tình huống | Tỷ lệ hoàn tất độc lập, yêu cầu hỗ trợ lặp lại |
| Chỉ xử lý ngoài ERP | Kiểm tra lý do chưa khởi tạo ERP, quyền và chính sách | Tỷ lệ giao dịch bắt đầu trên ERP |
| Nhập bù trễ | Thiết lập hàng đợi nhập bù và đối chiếu theo mã giao dịch | Thời gian nhập bù, số giao dịch trùng |

Sau khi thay đổi, dùng cùng định nghĩa chỉ số, cùng nguồn và kỳ quan sát phù hợp để đo lại. Nếu thay đổi định nghĩa hoặc mẫu số, phải công bố điểm bắt đầu của phương pháp mới và không so sánh trực tiếp với chuỗi cũ nếu không thể quy đổi.

Không đặt mục tiêu đưa tỷ lệ quay lại ngoài ERP về 0% bằng mọi giá. Một số ngoại lệ dự phòng hoặc giao dịch ngoài hệ thống được thiết kế hợp lệ có thể cần tồn tại. Mục tiêu là giảm hoạt động ngoài ERP không được kiểm soát và bảo đảm ngoại lệ hợp lệ có dấu vết, thời hạn và cách nhập bù.

## 12. Chất lượng dữ liệu, giới hạn và kiểm soát đo lường

### 12.1. Kiểm tra chất lượng nhật ký

Trước khi công bố, kiểm tra:

- Mã giao dịch và mã sự kiện có duy nhất theo quy tắc không.
- Các sự kiện có thời gian hợp lệ và thứ tự hợp lý không.
- Có sự kiện thiếu do tích hợp hoặc cấu hình audit không.
- Trạng thái trước/sau có phù hợp với luồng đã thiết kế không.
- Có bản ghi trùng do gửi lại hoặc nhập lại không.
- Mã vai trò và đơn vị có đúng tại thời điểm sự kiện không.
- Múi giờ và độ lệch đồng hồ giữa các hệ thống đã được xử lý chưa.
- Tỷ lệ dữ liệu không xác định nguồn hoặc không liên kết được với giao dịch là bao nhiêu.

Nếu một nguồn log không ghi nhận sự kiện, cần đánh dấu độ bao phủ dữ liệu thay vì coi sự kiện đó chưa xảy ra.

### 12.2. Kiểm soát đếm trùng

Một giao dịch có thể có nhiều dòng hàng, nhiều lần phê duyệt, nhiều lần thử gửi hoặc nhiều bản tin. Chỉ đếm một lần cho mỗi mã giao dịch trong tử số của tỷ lệ giao dịch, trừ khi chỉ số được định nghĩa rõ ở cấp sự kiện hoặc bước.

Khi một giao dịch bị hủy rồi tạo lại, cần xác định đó là một giao dịch mới hay cùng một nhu cầu nghiệp vụ theo quy tắc định danh. Báo cáo phải giữ quan hệ giữa bản gốc và bản thay thế để không làm tăng hoặc giảm giả tạo mẫu số.

### 12.3. Ngoại lệ hợp lệ

Các trường hợp sau có thể cần xử lý ngoài ERP theo thiết kế hoặc trong tình huống đặc biệt:

- Hệ thống gián đoạn và tổ chức kích hoạt quy trình dự phòng đã phê duyệt.
- Cơ quan hoặc đối tác yêu cầu thực hiện một bước trên cổng bên ngoài.
- Giao dịch cần chữ ký hoặc chứng từ vật lý theo quy định.
- Một quy trình đang trong giai đoạn chuyển tiếp được phê duyệt.
- Hệ thống bên ngoài là thành phần chính thức của kiến trúc.

Phải ghi nhận mã ngoại lệ, lý do, người phê duyệt, phạm vi, thời hạn và cách đồng bộ hoặc nhập bù. Báo cáo nên tách ngoại lệ được phê duyệt khỏi hành vi quay lại ngoài ERP không được kiểm soát.

### 12.4. Bảo vệ dữ liệu người dùng

Nhật ký giao dịch có thể chứa mã người dùng, thông tin khách hàng, giá trị giao dịch và lịch sử hành động. Cần:

- Chỉ thu thập trường cần thiết cho mục đích đo lường.
- Phân quyền truy cập log và báo cáo theo trách nhiệm.
- Ưu tiên tổng hợp theo vai trò, đơn vị và quy trình.
- Giả danh hoặc hạn chế hiển thị định danh cá nhân khi không cần.
- Tuân thủ thời hạn lưu giữ và chính sách bảo mật.
- Không dùng một chỉ số đơn lẻ để kết luận năng suất hoặc thái độ cá nhân.
- Ghi nhận mục đích khi cần truy cập dữ liệu chi tiết để điều tra.

## 13. Dashboard và nhịp báo cáo

### 13.1. Dashboard cho ban điều hành

Nên hiển thị:

- Tổng giao dịch đủ điều kiện và kỳ quan sát.
- Tỷ lệ hoàn tất đầu-cuối trên ERP.
- Tỷ lệ quay lại ngoài ERP.
- Tỷ lệ chỉ xử lý ngoài ERP.
- Tỷ lệ nhập song song và tỷ lệ nhập bù.
- Xu hướng theo tuần/tháng.
- Top bước quy trình có tỷ lệ rời cao.
- Đơn vị hoặc vai trò cần hỗ trợ, kèm quy mô mẫu.
- Các ngoại lệ được phê duyệt và rủi ro tồn dư.

### 13.2. Dashboard cho chủ quy trình

Nên hiển thị:

- Giao dịch theo trạng thái và tuổi tồn đọng.
- Bước cuối cùng được ghi nhận trên ERP.
- Lý do quay lại ngoài ERP.
- Giao dịch cần nhập bù và thời gian chờ.
- Tỷ lệ lỗi, sửa, hủy và thử lại.
- Danh sách hành động cải thiện, chủ sở hữu và hạn.

### 13.3. Nhịp báo cáo

| Nhịp | Nội dung | Người sử dụng |
|---|---|---|
| Hằng ngày trong giai đoạn ổn định | Giao dịch bị chặn, ngoại lệ, hàng đợi và sự cố | Vận hành và chủ quy trình |
| Hằng tuần | Tỷ lệ quay lại, điểm rời quy trình và nguyên nhân | Quản lý đơn vị, đội ERP, quản trị thay đổi |
| Hằng tháng | Xu hướng tiếp nhận, hoàn tất ERP và kết quả nghiệp vụ | Ban điều hành và chủ sở hữu lợi ích |
| Theo quý | Hiệu quả cải thiện, thay đổi quy trình và rủi ro tồn dư | Ban chỉ đạo/chủ sở hữu quy trình |

Tần suất phải phù hợp chu kỳ nghiệp vụ và mức độ rủi ro. Không kết luận từ một ngày bất thường hoặc một mẫu quá nhỏ.

## 14. Ví dụ hành động sau khi phát hiện tỷ lệ quay lại cao

Giả sử một đơn vị có tỷ lệ quay lại ngoài ERP cao tại bước xác nhận tồn kho. Phân tích cho thấy nhiều giao dịch bắt đầu trên ERP, nhưng nhân viên kho cập nhật số lượng trên bảng tính chung trước khi bộ phận bán hàng xác nhận đơn. Nhật ký ERP ghi nhận tồn khả dụng không được cập nhật kịp thời sau giao dịch nhận hàng.

Không nên bắt đầu bằng yêu cầu cấm bảng tính hoặc nhắc nhở người dùng. Cần kiểm tra:

1. Giao dịch nhận hàng có được ghi nhận đúng thời điểm không?
2. Tác vụ cập nhật tồn và giao diện có chạy đúng không?
3. Người dùng kho có đủ quyền và thiết bị tại điểm nhận không?
4. Quy trình có yêu cầu bước kiểm tra chất lượng trước khi tăng tồn khả dụng không?
5. Bảng tính đang được dùng như sổ giao dịch chính thức hay chỉ là bảng theo dõi tạm?
6. Có giao dịch trùng hoặc sai đơn vị tính không?

Nếu nguyên nhân là độ trễ tích hợp, hành động là sửa luồng đồng bộ, bổ sung cảnh báo và hướng dẫn người dùng cách xử lý khi tồn chưa cập nhật. Nếu nguyên nhân là thiếu quyền, cần điều chỉnh vai trò theo quy trình cấp quyền. Nếu bảng tính là công cụ chính thức trong một bước được phê duyệt, phải cập nhật bản đồ quy trình và định nghĩa chỉ số để không phân loại nhầm.

Sau cải thiện, chọn cohort mới, đo lại tỷ lệ quay lại ở bước xác nhận tồn, tỷ lệ hoàn tất ERP, độ chính xác tồn và thời gian xử lý. Chỉ đóng hành động khi dữ liệu cho thấy cải thiện bền vững qua chu kỳ phù hợp.

## 15. Danh sách kiểm tra

### Trước khi đo

- [ ] Đơn vị giao dịch và mã định danh được xác định.
- [ ] Tổng giao dịch thuộc phạm vi có nguồn độc lập với log ERP.
- [ ] Vai trò, đơn vị, loại giao dịch và kỳ đo được thống nhất.
- [ ] Các bước ERP bắt buộc và bước ngoài ERP trọng yếu được định nghĩa.
- [ ] Ngoại lệ được phê duyệt có mã và cách phân loại riêng.
- [ ] Cửa sổ quan sát phù hợp với chu kỳ nghiệp vụ.
- [ ] Nguồn log và độ bao phủ dữ liệu được xác nhận.

### Khi tính chỉ số

- [ ] Đếm giao dịch duy nhất, không đếm số sự kiện.
- [ ] Tách hoàn tất ERP, quay lại ngoài ERP, chỉ xử lý ngoài ERP và bị chặn.
- [ ] Mẫu số của từng tỷ lệ được công bố.
- [ ] Không coi sự kiện chưa có trong log là bằng chứng không xảy ra.
- [ ] Nhập song song và nhập bù được đo riêng.
- [ ] Ngoại lệ hợp lệ được tách khỏi hành vi ngoài quy trình.
- [ ] Hiển thị tử số, mẫu số, kỳ và quy mô mẫu.

### Sau khi đo

- [ ] Dựng lại hành trình và xác định bước rời quy trình.
- [ ] Phân tích theo vai trò, đơn vị và loại giao dịch.
- [ ] Xác minh nguyên nhân bằng log, chứng từ và quan sát.
- [ ] Không quy kết động cơ người dùng từ dữ liệu hành vi.
- [ ] Hành động cải thiện có chủ sở hữu, hạn và chỉ số đo lại.
- [ ] Kết quả được so sánh bằng cùng định nghĩa và kỳ phù hợp.
- [ ] Dữ liệu cá nhân và nhật ký được bảo vệ theo chính sách.

## 16. Kết luận

Nhật ký giao dịch giúp nhìn thấy cách quy trình ERP thực sự diễn ra: bước nào được thực hiện, ai hoặc vai trò nào thực hiện, giao dịch dừng ở đâu và trạng thái thay đổi ra sao. Khi kết hợp với nguồn độc lập về tổng giao dịch và bằng chứng hoạt động ngoài ERP, tổ chức có thể đo được tỷ lệ hoàn tất trên hệ thống, tỷ lệ quay lại công cụ cũ, tỷ lệ xử lý hoàn toàn ngoài ERP và tỷ lệ nhập bù.

Độ tin cậy của phép đo phụ thuộc vào định nghĩa giao dịch, mẫu số, mã liên kết, độ bao phủ log và cách phân loại ngoại lệ. Phải tách giao dịch bị chặn khỏi giao dịch thực sự quay lại xử lý ngoài ERP, đồng thời không nhầm tích hợp chính thức với công cụ cũ. Khi phát hiện tỷ lệ cao, cần điều tra điểm rời quy trình và nguyên nhân gốc trước khi đề xuất thay đổi.

Mức sử dụng quy trình mới chỉ bền vững khi người dùng có thể hoàn tất công việc trên ERP với dữ liệu đúng, quyền phù hợp và thời gian xử lý chấp nhận được. Vì vậy, kết quả đo phải dẫn đến hành động cải thiện có chủ sở hữu và được xác minh lại qua các chu kỳ nghiệp vụ tiếp theo.
