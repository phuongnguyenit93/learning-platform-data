# Change request với tác động thời gian, chi phí, dữ liệu và đào tạo

## 1. Change request là gì và vì sao phải kiểm soát?

Trong dự án **ERP_IMPLEMENTATION**, phạm vi thường được làm rõ dần qua lựa chọn giải pháp, khảo sát hiện trạng và chênh lệch (fit-gap), thiết kế quy trình, cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban, cutover, nghiệm thu và hỗ trợ vận hành. Trong quá trình đó, doanh nghiệp có thể phát hiện nhu cầu mới, quy định thay đổi, hệ thống nguồn phát sinh giới hạn hoặc giả định ban đầu không còn đúng.

**Change request (CR)** là yêu cầu chính thức đề nghị thay đổi một phần đã được thống nhất trong đường cơ sở dự án, chẳng hạn phạm vi, yêu cầu, thiết kế, lịch, ngân sách, dữ liệu, tích hợp, phân quyền, tiêu chí nghiệm thu hoặc kế hoạch đào tạo. CR giúp các bên hiểu rõ **thay đổi là gì, vì sao cần, tác động ra sao, ai quyết định, ai thực hiện và bằng chứng nào xác nhận đã hoàn tất**.

Nếu thực hiện yêu cầu mới mà không qua kiểm soát, dự án dễ gặp:

- Phạm vi tăng nhưng lịch và ngân sách không được điều chỉnh.
- Một thay đổi trường dữ liệu làm hỏng mapping, báo cáo, giao diện và các lần migration đã kiểm thử.
- Quy trình mới được cấu hình nhưng người dùng không được đào tạo, dẫn đến thao tác sai sau go-live.
- Đối tác triển khai làm thêm ngoài hợp đồng nhưng không rõ chi phí, trách nhiệm hoặc điều kiện nghiệm thu.
- Một bản thiết kế cũ vẫn được dùng để kiểm thử trong khi cấu hình đã đổi.

CR không nhằm ngăn mọi thay đổi. Nó bảo đảm thay đổi được xem xét trên cùng một cơ sở, được phê duyệt đúng thẩm quyền và được cập nhật đồng bộ trong toàn bộ dự án.

## 2. Phân biệt CR với làm rõ, lỗi và công việc đã nằm trong phạm vi

Không phải mọi câu hỏi hoặc lỗi đều là CR. Phân loại đúng giúp tránh quy trình quá nặng cho việc thường ngày và tránh dùng nhãn “bug” để đưa thêm phạm vi miễn phê duyệt.

| Loại | Đặc điểm | Cách xử lý |
|---|---|---|
| **Làm rõ yêu cầu (clarification)** | Giải thích nội dung đã được duyệt mà không thay đổi kết quả, phạm vi hoặc tiêu chí. | Ghi câu trả lời, cập nhật tài liệu nếu cần; xác nhận không đổi baseline. |
| **Lỗi (defect/bug)** | Sản phẩm không đáp ứng yêu cầu hoặc thiết kế đã duyệt. | Ghi defect, mức độ, tái hiện, sửa và kiểm thử lại theo quy trình lỗi/hợp đồng. |
| **Công việc trong phạm vi** | Đã có trong baseline, chỉ cần thực hiện hoặc hoàn thiện đúng cam kết. | Theo dõi task, không tạo CR chỉ vì công việc tốn thời gian như dự kiến. |
| **CR thay đổi phạm vi/thiết kế** | Thêm, bỏ hoặc sửa yêu cầu, quy trình, dữ liệu, tích hợp, quyền, báo cáo hoặc tiêu chí đã duyệt. | Phân tích tác động, trình phê duyệt, cập nhật baseline sau quyết định. |
| **CR do thay đổi bên ngoài** | Quy định, đối tác, hệ thống nguồn, nền tảng hoặc điều kiện kinh doanh thay đổi sau khi baseline được duyệt. | Đánh giá tính bắt buộc, thời hạn, phương án tuân thủ và tác động. |
| **Yêu cầu khẩn cấp** | Cần hành động sớm để xử lý rủi ro nghiêm trọng hoặc tránh gián đoạn. | Dùng quy trình khẩn cấp đã được governance cho phép, có giới hạn, phê duyệt và hậu kiểm. |

Ví dụ: màn hình nhập PO không lưu được trường đã có trong thiết kế là **defect**. Đề nghị bổ sung một bước duyệt mới theo pháp nhân sau khi thiết kế đã ký là **CR**. Việc nhà cung cấp thay API làm phát sinh cách kết nối mới có thể là CR do thay đổi bên ngoài, dù mục tiêu nghiệp vụ không đổi.

Nếu một yêu cầu được gọi là defect nhưng phân tích cho thấy nó chưa từng có trong yêu cầu hoặc tiêu chí đã duyệt, nhóm dự án phải đưa ra bằng chứng và thống nhất phân loại; không tự động tính là lỗi miễn phí hoặc tự động tính là thay đổi tính phí.

## 3. Đường cơ sở và nguyên tắc kiểm soát thay đổi

CR cần so sánh với một **đường cơ sở (baseline)** đã được phê duyệt. Nếu không xác định bản nào là chuẩn, không thể biết yêu cầu đang thay đổi điều gì.

Các baseline thường cần quản lý:

| Baseline | Nội dung |
|---|---|
| Phạm vi/yêu cầu | Pháp nhân, địa điểm, quy trình, phân hệ, yêu cầu chức năng/phi chức năng và tiêu chí nghiệm thu. |
| Thiết kế/kiến trúc | Quy trình TO-BE, dữ liệu, tích hợp, phân quyền, báo cáo, phiên bản giải pháp và quyết định kiến trúc. |
| Tiến độ | Mốc, thời lượng, phụ thuộc, đường găng và ngày cutover/go-live. |
| Chi phí | Ngân sách được duyệt, hợp đồng/SOW, nguồn lực và dự phòng theo quy chế. |
| Dữ liệu | Phạm vi nguồn/đích, mapping, chất lượng, snapshot, lịch sử và quy tắc đối soát. |
| Kiểm thử/nghiệm thu | Kịch bản, ngưỡng đạt, lỗi chặn, người chấp nhận và bằng chứng. |
| Đào tạo/vận hành | Nhóm người dùng, chương trình, tài liệu, hỗ trợ và điều kiện bàn giao. |

Nguyên tắc quan trọng:

1. **Không triển khai CR chưa được duyệt**, trừ hành động khẩn cấp nằm trong thẩm quyền và quy trình đã phê duyệt.
2. **Đánh giá tác động liên chiều**, ngay cả khi yêu cầu có vẻ nhỏ. Một trường dữ liệu mới có thể ảnh hưởng cả báo cáo, tích hợp, bảo mật, migration và đào tạo.
3. **Giữ lịch sử quyết định**: nội dung trước/sau, lý do, người đề xuất, người thẩm định, quyết định, ngày hiệu lực và phiên bản baseline.
4. **Cập nhật đồng bộ** các tài liệu bị ảnh hưởng sau phê duyệt; không chỉ sửa ticket hoặc backlog.
5. **Tách yêu cầu được duyệt khỏi dự báo**: CR đang chờ quyết định vẫn phải được theo dõi về rủi ro và kịch bản, nhưng chưa trở thành phạm vi cam kết.
6. **Không che vượt ngân sách bằng cách tự tăng baseline**: phải lưu BAC/ngân sách gốc, thay đổi đã phê duyệt và baseline hiện hành.

## 4. Vòng đời quản lý một CR

### 4.1. Các bước chuẩn

| Bước | Hoạt động | Đầu ra |
|---|---|---|
| 1. Tiếp nhận | Người dùng, process owner, IT hoặc đối tác nêu vấn đề và kết quả mong muốn. | CR ID, người đề xuất, ngày, mô tả và lý do. |
| 2. Phân loại | Xác định clarification, defect, trong phạm vi, CR hay yêu cầu khẩn cấp. | Kết luận phân loại và căn cứ. |
| 3. Sàng lọc | Kiểm tra tính cần thiết, trùng lặp, phạm vi, thời hạn và thông tin còn thiếu. | Chấp nhận phân tích, trả bổ sung hoặc từ chối sớm. |
| 4. Phân tích tác động | Đánh giá lịch, chi phí, dữ liệu, đào tạo cùng các ảnh hưởng kỹ thuật/nghiệp vụ. | Impact assessment, phương án và ước tính. |
| 5. Thẩm định | Process owner, kiến trúc, dữ liệu, IT, tài chính, bảo mật và đối tác xem xét phần liên quan. | Ý kiến chuyên môn, rủi ro, điều kiện. |
| 6. Quyết định | Cấp có thẩm quyền chấp thuận, từ chối, hoãn hoặc yêu cầu sửa đề xuất. | Quyết định có người ký và ngày hiệu lực. |
| 7. Cập nhật baseline | Sửa phạm vi, kế hoạch, ngân sách, thiết kế, kiểm thử, dữ liệu và đào tạo. | Baseline mới, traceability và kế hoạch thực hiện. |
| 8. Thực hiện | Cấu hình/phát triển, tích hợp, làm sạch/chuyển dữ liệu, đào tạo và kiểm thử. | Deliverables và log thực hiện. |
| 9. Xác minh | Chạy kiểm thử, đối soát và xác nhận tiêu chí chấp nhận CR. | Bằng chứng pass, defect còn lại và sign-off. |
| 10. Đóng CR | Xác nhận triển khai đúng quyết định, tài liệu và vận hành đã cập nhật. | Trạng thái closed, bài học và liên kết tài liệu. |

### 4.2. Trạng thái nên dùng

- **New:** vừa tiếp nhận, chưa phân loại.
- **Under triage:** đang xác định loại và mức độ cần thiết.
- **Impact assessment:** đang phân tích tác động và phương án.
- **Pending approval:** đã đủ hồ sơ, chờ cấp có thẩm quyền.
- **Approved:** được chấp thuận với phạm vi/điều kiện rõ.
- **Rejected:** không được chấp thuận, có lý do.
- **Deferred:** hoãn sang mốc hoặc đợt sau, không được coi là đã duyệt.
- **In implementation:** đang thực hiện theo baseline mới.
- **In verification:** đang kiểm thử và xác nhận.
- **Closed:** đạt tiêu chí, tài liệu và trách nhiệm bàn giao đã cập nhật.
- **Cancelled:** người đề xuất rút yêu cầu hoặc nhu cầu không còn.

Không chuyển thẳng từ **Pending approval** sang **In implementation**. Nếu CR được duyệt có điều kiện, điều kiện phải được đáp ứng trước khi mở phần công việc bị ràng buộc.

## 5. Phân tích tác động thời gian

Đánh giá lịch không chỉ cộng số ngày phát triển. Cần xác định phụ thuộc, đường găng, nguồn lực, cửa sổ kiểm thử, lịch đóng sổ, ngày cutover và các mốc bị ảnh hưởng.

### 5.1. Các câu hỏi cần trả lời

1. Yêu cầu cần phân tích, thiết kế, cấu hình/phát triển và review bao lâu?
2. Có phải thay đổi giao diện, migration, báo cáo hoặc dữ liệu lịch sử không?
3. Có cần thêm vòng SIT, UAT, kiểm thử hồi quy, diễn tập cutover hoặc đào tạo không?
4. Công việc có thể làm song song với phần khác hay nằm trên đường găng?
5. Có phụ thuộc nhà cung cấp, ngân hàng, hệ thống nguồn, lịch nghỉ, kỳ khóa sổ hoặc phê duyệt bên ngoài không?
6. Nguồn lực chuyên gia có sẵn đúng thời điểm hay phải chờ/thuê thêm?
7. Nếu giữ ngày go-live, có thể giảm phạm vi, chia wave hoặc triển khai tạm có kiểm soát không?

### 5.2. Cách lượng hóa

Lập kế hoạch trước/sau CR theo từng công việc và mối phụ thuộc:

| Công việc | Thời lượng | Phụ thuộc | Có thể song song? | Ảnh hưởng mốc |
|---|---:|---|---|---|
| Thiết kế/duyệt thay đổi | 3 ngày | CR được chấp nhận phân tích | Không | Bắt đầu nhánh công việc mới. |
| Cấu hình/phát triển | 8 ngày | Thiết kế được duyệt | Một phần | Build và SIT. |
| Chuẩn bị dữ liệu/mapping | 5 ngày | Data owner cung cấp mẫu | Có thể song song build | Migration rehearsal. |
| SIT và hồi quy | 4 ngày | Build và dữ liệu thử sẵn sàng | Sau build | UAT readiness. |
| UAT và đào tạo bổ sung | 3 ngày | SIT đạt, tài liệu sẵn sàng | Có thể song song một phần | Readiness/cutover. |

Không cộng máy móc tất cả thời lượng nếu các việc song song. PM cần lập sơ đồ phụ thuộc hoặc cập nhật lịch có đường găng để xác định **ngày hoàn tất thực tế**. Nếu công việc mới làm dịch chuyển một mốc không nằm trên đường găng, ngày go-live có thể không đổi; tuy nhiên vẫn phải kiểm tra khả năng nguồn lực và cửa sổ release.

### 5.3. Các lựa chọn xử lý lịch

- Giữ nguyên ngày go-live bằng cách chuyển yêu cầu sang wave sau, nếu không ảnh hưởng điều kiện bắt buộc.
- Tăng nguồn lực hoặc làm song song, nhưng phải tính chi phí và rủi ro phối hợp.
- Dịch chuyển mốc, gia hạn hợp đồng hoặc thay đổi thứ tự triển khai.
- Giảm phạm vi khác đã được sponsor chấp thuận để bù tải.
- Tách phần thay đổi thành release riêng sau go-live với kiểm soát vận hành rõ.

Không rút ngắn thời lượng kiểm thử hoặc bỏ đào tạo chỉ để giữ ngày mốc nếu điều đó làm mất tiêu chí chất lượng hoặc an toàn vận hành.

## 6. Phân tích tác động chi phí

Chi phí CR cần phản ánh toàn bộ nguồn lực để hoàn thành và duy trì thay đổi, không chỉ số ngày lập trình.

### 6.1. Thành phần cần ước tính

| Nhóm | Ví dụ chi phí |
|---|---|
| Phân tích/thiết kế | Workshop, fit-gap, kiến trúc, tài liệu, thẩm định nghiệp vụ. |
| Cấu hình/phát triển | Giờ công consultant, developer, architect, chuyên gia nghiệp vụ. |
| Tích hợp/hạ tầng | API, middleware, môi trường, license, thiết bị, lưu trữ và giám sát. |
| Dữ liệu | Profiling, làm sạch, mapping, migration, đối soát và chạy lại. |
| Kiểm thử | SIT, UAT, regression, hiệu năng, bảo mật và diễn tập cutover. |
| Đào tạo/thay đổi | Tài liệu, lớp học, trainer, thời gian người dùng, truyền thông và hỗ trợ tại chỗ. |
| Vận hành định kỳ | License/dịch vụ, support, monitoring, bảo trì và xử lý lỗi. |
| Rủi ro/dự phòng | Khối lượng chưa chắc chắn, phụ thuộc ngoài, tỷ giá hoặc thay đổi lịch. |

### 6.2. Công thức và cách trình bày

\[
\begin{aligned}
C_{\text{CR, one-off}}={}&C_{\text{phân tích}}+C_{\text{thiết kế}}+
C_{\text{build}}+C_{\text{data}}\\
&+C_{\text{test}}+C_{\text{đào tạo}}+C_{\text{cutover}}\\
C_{\text{CR, recurring}}={}&C_{\text{license/dịch vụ}}+
C_{\text{support}}+C_{\text{bảo trì mỗi kỳ}}\\
C_{\text{CR, total}}={}&C_{\text{CR, one-off}}+
\sum C_{\text{CR, recurring}}+C_{\text{dự phòng được duyệt}}
\end{aligned}
\]

Tách rõ **chi phí một lần**, **chi phí định kỳ**, **chi phí nội bộ**, **chi phí đối tác**, **thuế/phí** và **dự phòng**. Nêu tiền tệ, đơn giá, cơ sở tính, kỳ dự báo và giả định. Nếu dự án theo dõi EAC, cập nhật chi phí thực tế (AC), cam kết còn mở và ETC để xác định EAC mới; không cộng toàn bộ PO vào chi phí tương lai lần thứ hai.

### 6.3. Phân tích nguồn ngân sách

CR cần chỉ rõ nguồn tiền: ngân sách dự án còn dư, dự phòng được phép sử dụng, ngân sách vận hành của đơn vị, ngân sách đầu tư bổ sung hay thay đổi hợp đồng. **Có ngân sách chưa dùng không đồng nghĩa CR tự động được duyệt.** Cần kiểm tra mục tiêu, thẩm quyền, điều kiện hợp đồng và tác động lên lợi ích đầu tư.

## 7. Phân tích tác động dữ liệu

Thay đổi quy trình hoặc chức năng thường kéo theo thay đổi dữ liệu. Đây là chiều dễ bị bỏ sót vì ảnh hưởng có thể chỉ xuất hiện khi migration, đối soát, báo cáo hoặc tích hợp chạy thật.

### 7.1. Những câu hỏi về dữ liệu

- Có thêm pháp nhân, kho, địa điểm, mã hàng, nhà cung cấp, khách hàng hoặc trường dữ liệu không?
- Trường mới là bắt buộc hay tùy chọn? Hệ thống nguồn nào có thể cung cấp và ai là data owner?
- Có phải đổi khóa, quy tắc mã hóa, đơn vị tính, trạng thái, mapping hoặc quan hệ tham chiếu không?
- Có cần chuyển dữ liệu lịch sử, số dư mở, giao dịch đang xử lý hoặc chỉ áp dụng từ ngày hiệu lực?
- Các báo cáo, dashboard, API, file trao đổi, ETL và quy tắc hạch toán nào bị ảnh hưởng?
- Dữ liệu có nhạy cảm hoặc có yêu cầu phân quyền, lưu giữ, che dữ liệu hay xóa bản sao không?
- Làm sao chứng minh số lượng, giá trị và quan hệ nguồn–đích không bị thiếu/trùng?

### 7.2. Phân loại tác động dữ liệu

| Loại tác động | Việc cần làm |
|---|---|
| Thêm trường/danh mục | Xác định nguồn, owner, bắt buộc, kiểm tra hợp lệ, mapping và quyền. |
| Đổi cấu trúc/khóa | Đánh giá hệ thống phụ thuộc, chuyển đổi dữ liệu cũ và khả năng tương thích giao diện. |
| Thêm đơn vị/kho/pháp nhân | Chuẩn hóa mã, số dư, quyền, báo cáo và quan hệ liên công ty. |
| Đổi quy tắc trạng thái | Xác định cách xử lý bản ghi cũ, chuyển trạng thái, giao dịch đang mở và lịch sử. |
| Thêm dữ liệu lịch sử | Ước lượng khối lượng, chất lượng, thời gian nạp, lưu trữ và đối soát. |
| Thay đổi dữ liệu nhạy cảm | Đánh giá mục đích sử dụng, quyền tối thiểu, log, truyền/lưu trữ và thời hạn giữ. |

### 7.3. Kiểm soát migration và đối soát sau CR

Nếu CR được duyệt, cập nhật data inventory, mapping specification, data quality rules, test data, migration runbook và tiêu chí đối soát. Nếu đã chạy rehearsal hoặc UAT, xác định lần nào phải chạy lại và tập dữ liệu nào cần nạp lại.

Tối thiểu phải có:

- Snapshot/phiên bản dữ liệu nguồn và bộ lọc áp dụng.
- Quy tắc mapping/chuyển đổi có phiên bản.
- Báo cáo số dòng, số lượng, tổng giá trị và các khóa tham chiếu.
- Danh sách lỗi/reject, người xử lý và quyết định ngoại lệ.
- Đối soát nguồn–đích sau nạp và xác nhận của data owner/kế toán/kho theo miền.

Không được coi “import thành công” là bằng chứng dữ liệu đúng nghiệp vụ. CR làm thay đổi số dư hoặc logic hạch toán cần có kiểm soát tài chính riêng và phê duyệt của người có thẩm quyền.

## 8. Phân tích tác động đào tạo và thay đổi tổ chức

Một thay đổi đã cấu hình đúng vẫn có thể thất bại nếu người dùng không biết thao tác, không hiểu quy trình mới hoặc không được cấp quyền phù hợp. Vì vậy, đào tạo là một phần của impact assessment, không phải việc phụ làm sát ngày go-live.

### 8.1. Xác định nhóm bị ảnh hưởng

Phân tích theo **vai trò và công việc thực tế**, không chỉ theo phòng ban:

| Nhóm | Nội dung có thể phải học lại |
|---|---|
| Người đề nghị/người nhập | Trường mới, điều kiện hợp lệ, quy trình gửi, xử lý cảnh báo. |
| Người phê duyệt | Tiêu chí duyệt, tuyến mới, ngoại lệ, thời hạn và trách nhiệm. |
| Nhân viên kho/vận hành | Thao tác quét mã, vị trí, giao nhận, kiểm kê hoặc quy trình mới. |
| Kế toán/tài chính | Hạch toán, đối soát, báo cáo, điều kiện khóa kỳ và xử lý sai lệch. |
| IT/helpdesk | Vai trò/quyền, hỗ trợ lỗi, log, tích hợp và khôi phục. |
| Quản lý/key user | Điều phối, kiểm tra kết quả, xử lý ngoại lệ và hướng dẫn tại đơn vị. |

### 8.2. Ước tính khối lượng đào tạo

Xác định số người, vai trò, số lớp, thời lượng, ngôn ngữ, ca làm việc, địa điểm, tài liệu, môi trường thực hành, trainer và người thay thế. Có thể tính:

\[
\text{Person-days}=\sum(\text{số học viên}\times\text{số ngày học mỗi người})
\]

Chỉ tiêu này đo thời gian người học, chưa bao gồm thời gian chuẩn bị tài liệu, tổ chức lớp và hỗ trợ sau đào tạo. Chi phí đào tạo phải tính cả phần thời gian vận hành bị rút khỏi công việc thường ngày nếu doanh nghiệp đưa chi phí nội bộ vào mô hình.

### 8.3. Tiêu chí hoàn thành đào tạo

- Nội dung và tài liệu phản ánh đúng phiên bản cấu hình được duyệt.
- Người dùng mục tiêu được mời và có tỷ lệ tham dự theo ngưỡng đã thống nhất.
- Có bài thực hành hoặc kiểm tra năng lực cho thao tác rủi ro cao.
- Người chưa đạt có kế hoạch đào tạo bù và không được cấp quyền thực hiện tác vụ nhạy cảm khi chưa đáp ứng điều kiện.
- Key user, helpdesk và đội vận hành có runbook, FAQ, đầu mối escalation và tài liệu cập nhật.

Nếu CR thay đổi sau khi đào tạo đã hoàn tất, phải đánh giá nội dung nào lỗi thời, nhóm nào cần đào tạo bổ sung và cách truyền thông thay đổi. Không giả định một email thông báo thay thế được đào tạo cho quy trình phức tạp.

## 9. Đánh giá tổng hợp và các phương án quyết định

Impact assessment cần có một bản tổng hợp dễ đọc cho người phê duyệt. Mỗi chiều nên có **tác động định lượng, giả định, mức độ chắc chắn, owner và phương án giảm thiểu**.

| Chiều | Tối thiểu phải báo cáo | Câu hỏi quyết định |
|---|---|---|
| Thời gian | Số ngày công, thời lượng lịch, phụ thuộc, đường găng, mốc bị dịch. | Có ảnh hưởng cutover/go-live hoặc kỳ kinh doanh không? |
| Chi phí | Chi phí một lần, định kỳ, nội bộ/đối tác, dự phòng, EAC mới. | Ai cấp ngân sách và lợi ích có tương xứng không? |
| Dữ liệu | Nguồn, phạm vi, trường/khóa, mapping, migration, đối soát, bảo mật. | Có thể đảm bảo dữ liệu đầy đủ, đúng và truy vết được không? |
| Đào tạo | Nhóm người dùng, số người/ngày, tài liệu, lịch, kiểm tra năng lực. | Người dùng có sẵn sàng vận hành theo quy trình mới không? |
| Phạm vi/chất lượng | Yêu cầu, thiết kế, test case, tiêu chí nghiệm thu và rủi ro. | Thay đổi có làm mất hiệu lực kết quả đã kiểm thử không? |
| Hợp đồng/nhà cung cấp | SOW, license, điều khoản, phụ thuộc, trách nhiệm và thời hạn. | Có cần phụ lục hợp đồng hoặc phê duyệt bên thứ ba không? |

### 9.1. Các lựa chọn

- **Approve:** chấp thuận toàn bộ CR theo phạm vi, lịch, chi phí và điều kiện đã ghi.
- **Approve with conditions:** chấp thuận có giới hạn và hành động bắt buộc; chỉ triển khai phần được phép sau khi điều kiện tiên quyết đạt.
- **Defer:** chuyển sang release/wave sau; ghi rõ không nằm trong cam kết hiện tại.
- **Reject:** từ chối, nêu căn cứ và phương án thay thế nếu có.
- **Request more information:** trả lại để bổ sung tác động, bằng chứng hoặc phân tích phương án.

Không nên chỉ có lựa chọn “đồng ý/không đồng ý” nếu người phê duyệt cần cân nhắc giữ ngày go-live, chia đợt hoặc dùng giải pháp tạm.

## 10. Mẫu biểu CR và hồ sơ phê duyệt

Một CR có thể dùng mẫu sau:

| Trường | Nội dung |
|---|---|
| CR ID / ngày / người đề xuất | Mã duy nhất, ngày tạo, vai trò và đơn vị. |
| Tiêu đề / loại | Tên ngắn; clarification, defect, scope change, external change hoặc emergency. |
| Baseline bị ảnh hưởng | ID/phiên bản yêu cầu, thiết kế, lịch, ngân sách, dữ liệu, test hoặc đào tạo. |
| Mô tả hiện trạng | Quy trình hiện tại, vấn đề, bằng chứng và tác động nếu không thay đổi. |
| Thay đổi đề xuất | Trước/sau, phạm vi áp dụng, pháp nhân, quy trình, người dùng và ngày hiệu lực. |
| Lý do và lợi ích | Bắt buộc, giảm rủi ro, tăng hiệu quả hay ưu tiên kinh doanh; có căn cứ. |
| Phân tích thời gian | Công việc mới, phụ thuộc, đường găng, mốc trước/sau và phương án giảm ảnh hưởng. |
| Phân tích chi phí | One-off, recurring, nội bộ, đối tác, dự phòng, ngân sách và EAC. |
| Phân tích dữ liệu | Nguồn, cấu trúc, mapping, migration, đối soát, bảo mật và owner. |
| Phân tích đào tạo | Nhóm, số người, nội dung, person-days, lịch và cách xác nhận năng lực. |
| Rủi ro/phương án | Rủi ro, mức độ, kiểm soát, phương án chuẩn/tạm và hậu quả nếu hoãn. |
| Khuyến nghị | Approve, conditional, defer, reject hoặc cần thêm thông tin. |
| Ý kiến/phê duyệt | Process owner, PM, IT/kiến trúc, dữ liệu, tài chính, bảo mật, sponsor/CCB theo thẩm quyền. |
| Kế hoạch thực hiện | Owner, task, mốc, test, đào tạo, cập nhật tài liệu và ngày hiệu lực. |
| Tiêu chí đóng | Bằng chứng đạt, sign-off, tài liệu cập nhật và owner vận hành. |

### 10.1. Mẫu tóm tắt cho Change Control Board

~~~text
CR ID / Title:
Requestor / Business Owner:
Reason and evidence:
Current baseline / version:
Proposed before -> after:
Affected entity / process / users:
Schedule impact: days, dependencies, critical-path milestones
Cost impact: one-off / recurring / internal / vendor / EAC
Data impact: source, fields, mapping, migration, reconciliation
Training impact: roles, learners, person-days, readiness
Risks and alternatives:
Recommendation: APPROVE / CONDITIONAL / DEFER / REJECT
Decision / approvers / date:
New baseline version:
Implementation owner / due date:
Acceptance evidence / closure criteria:
~~~

## 11. Tình huống minh họa: bổ sung kho K02 vào đợt triển khai ERP

**Bối cảnh giả định:** Dự án triển khai ERP cho công ty phân phối đã chốt phạm vi đợt 1 gồm một pháp nhân và kho K01. Sau khi baseline thiết kế và kế hoạch migration được duyệt, ban vận hành đề nghị đưa thêm **kho K02** vào cùng đợt go-live để tránh phải quản lý tồn kho trên hai hệ thống. Kho mới cần danh mục vị trí, quét mã vạch, dữ liệu tồn đầu kỳ, tích hợp thiết bị và đào tạo người dùng.

CR này là một **thay đổi phạm vi** vì K02 chưa nằm trong baseline. Không được xem là công việc mặc định trong cấu hình kho K01.

### 11.1. Mô tả thay đổi

| Thuộc tính | Baseline hiện tại | Đề xuất CR-017 |
|---|---|---|
| Địa điểm | Chỉ K01 | Thêm K02 trong cùng pháp nhân. |
| Quy trình | Nhận, xuất, chuyển kho và kiểm kê tại K01 | Áp dụng các quy trình tương tự tại K02, thêm quét mã vạch. |
| Dữ liệu | Danh mục hàng và tồn đầu kỳ K01 | Thêm vị trí K02, tồn theo mã hàng/lô/đơn vị tính và dữ liệu đang chuyển. |
| Tích hợp | Chưa có giao diện thiết bị K02 | Thêm kết nối thiết bị quét và kiểm thử luồng nhận/xuất. |
| Người dùng | Nhóm kho K01 | Thêm 24 người dùng thuộc các vai trò liên quan K02. |

### 11.2. Tác động thời gian

Ước tính của nhóm dự án:

| Công việc | Thời lượng lịch | Quan hệ |
|---|---:|---|
| Khảo sát, thiết kế vị trí và quy trình K02 | 3 ngày | Bắt đầu sau khi CR được chấp thuận phân tích. |
| Cấu hình và tích hợp thiết bị | 3 tuần | Có thể bắt đầu sau thiết kế; nằm trên đường găng của nhánh kho K02. |
| Làm sạch và nạp dữ liệu K02 | 2 tuần | Có thể chạy song song một phần với cấu hình. |
| SIT/UAT bổ sung | 1 tuần | Sau khi build và dữ liệu thử sẵn sàng. |
| Đào tạo và diễn tập kho | 3 ngày | Có thể song song một phần với UAT; phải hoàn tất trước readiness. |

Sau khi lập lịch phụ thuộc, PM xác định CR làm dịch chuyển mốc go-live **4 tuần** so với baseline nếu giữ nguyên toàn bộ phạm vi và nguồn lực. Con số này là kết quả giả định của lịch có chồng lấp công việc, không phải phép cộng 3 + 2 + 1 tuần. Nếu có phương án tăng nguồn lực hoặc tách một phần chức năng K02 sang wave sau, phải lập lịch lại và chứng minh đường găng thực tế.

### 11.3. Tác động chi phí

Đơn vị **triệu VND**, toàn bộ là ước tính minh họa:

| Hạng mục | Chi phí một lần |
|---|---:|
| Phân tích và thiết kế K02 | 20 |
| Cấu hình vị trí và quy trình kho | 45 |
| Tích hợp thiết bị quét | 55 |
| Làm sạch, mapping và migration | 30 |
| SIT/UAT và regression | 20 |
| Đào tạo, tài liệu và hỗ trợ tại chỗ | 15 |
| Dự phòng được đề xuất | 15 |
| **Tổng một lần** | **200** |

Ngoài ra, chi phí hỗ trợ thiết bị và giám sát giao diện ước tính **24 triệu VND/năm**. Với thời gian đánh giá ba năm và giả định không tăng giá:

\[
C_{\text{3 năm}}=200+3\times24=272\text{ triệu VND}
\]

Con số 200 triệu là ngân sách một lần đề xuất; 72 triệu là chi phí định kỳ ba năm. Cần xác định chi phí nào do dự án, pháp nhân hoặc ngân sách vận hành chịu. Nếu 15 triệu dự phòng được dùng không hết, chi phí thực tế sẽ thấp hơn mức trần; không ghi nhận toàn bộ dự phòng như chi phí đã phát sinh.

### 11.4. Tác động dữ liệu

- Thêm mã kho **K02**, vị trí/bin và quy tắc mã hóa phù hợp template.
- Xác định danh mục HH hiện có có dùng chung không; tránh tạo mã hàng mới trùng với K01.
- Trích xuất tồn đầu kỳ theo mã hàng, lô/serial nếu áp dụng, đơn vị tính, vị trí và trạng thái hàng.
- Xác định hàng đang vận chuyển, hàng giữ chỗ, hàng lỗi và giao dịch chưa hoàn tất tại ngày cutover.
- Xây mapping, kiểm tra khóa, tổng số lượng và giá trị tồn; data owner kho và kế toán ký đối soát.
- Cập nhật báo cáo tồn theo kho và báo cáo hợp nhất để K02 không làm sai tổng toàn pháp nhân.

Tiêu chí nghiệm thu dữ liệu phải xác định ngưỡng sai lệch được phép theo chính sách doanh nghiệp; với số dư tồn trọng yếu, không tự đặt một tỷ lệ chấp nhận chung nếu chưa có chủ tài chính/kho phê duyệt.

### 11.5. Tác động đào tạo

Giả sử có 24 người:

| Nhóm người dùng | Số người | Nội dung |
|---|---:|---|
| Nhân viên kho | 12 | Nhận, xuất, chuyển vị trí, quét mã, kiểm kê và xử lý lỗi thiết bị. |
| Giám sát kho | 4 | Duyệt điều chỉnh, kiểm soát tồn, xử lý ngoại lệ và báo cáo. |
| Mua hàng/kế hoạch | 3 | Theo dõi giao hàng đến K02, lịch nhận và xử lý thiếu/thừa. |
| Kế toán | 3 | Đối soát tồn, giá trị và giao dịch chuyển tiếp. |
| IT/helpdesk | 2 | Thiết bị, giao diện, log và xử lý sự cố. |

Nếu mỗi người cần **2 ngày đào tạo**, tổng khối lượng là:

\[
24\times2=48\text{ person-days}
\]

Phải bố trí lớp theo ca làm việc, môi trường thực hành, tài liệu phiên bản mới và người đào tạo thay thế. Key user cần thực hành nhận/xuất, quét lỗi, gửi lại giao dịch và kiểm kê; không chỉ tham dự buổi giới thiệu.

### 11.6. Phương án và khuyến nghị

| Phương án | Lợi ích | Tác động/rủi ro |
|---|---|---|
| A. Thêm K02 vào đợt 1 | Một lần chuyển đổi; quy trình và báo cáo kho thống nhất ngay. | Dịch go-live 4 tuần trong ước tính hiện tại; thêm 200 triệu chi phí một lần và 24 triệu/năm. |
| B. Giữ K01 ở đợt 1, đưa K02 sang wave 2 | Bảo vệ ngày go-live hiện tại và giảm rủi ro phạm vi. | Tạm thời phải kiểm soát dữ liệu/giao dịch giữa hai hệ thống; có chi phí triển khai wave 2. |
| C. Mở K02 với quy trình tạm | Có thể đáp ứng nhu cầu ngắn hạn nếu có đối soát và quyền kiểm soát. | Rủi ro thao tác thủ công, nhập trùng và chi phí vận hành; cần ngày kết thúc rõ. |

**Khuyến nghị mẫu:** trình CCB lựa chọn A hoặc B sau khi vận hành và tài chính xác nhận mức độ cấp thiết, lợi ích, nguồn ngân sách và tác động tới ngày go-live. Không tự động chọn A chỉ vì có ngân sách; cũng không chọn B nếu tồn kho hai hệ thống tạo rủi ro không thể kiểm soát.

### 11.7. Tiêu chí đóng CR-017

- K02 được cấu hình và tích hợp theo thiết kế được duyệt; kiểm thử luồng nhận/xuất và xử lý lỗi đạt.
- Tồn đầu kỳ và giao dịch mở được nạp, đối soát và ký xác nhận bởi chủ dữ liệu.
- Báo cáo K01/K02 và tổng pháp nhân khớp tổng kiểm soát.
- 24 người dùng được đào tạo theo vai trò; người chưa đạt được đào tạo bù trước khi cấp quyền tác nghiệp.
- Runbook thiết bị, tích hợp, xử lý lỗi, kiểm kê và hỗ trợ được bàn giao.
- Baseline lịch, chi phí, phạm vi, test và đào tạo được cập nhật; các quyết định và bằng chứng liên kết với CR-017.

## 12. Phê duyệt, quyền hạn và xử lý CR khẩn cấp

### 12.1. Vai trò tham gia

| Vai trò | Trách nhiệm |
|---|---|
| Người đề xuất | Nêu nhu cầu, lý do, kết quả mong muốn và phạm vi bị ảnh hưởng. |
| Process owner | Xác nhận nhu cầu nghiệp vụ, ưu tiên và tiêu chí chấp nhận. |
| PM doanh nghiệp/đối tác | Điều phối phân tích tác động, cập nhật lịch, rủi ro và kế hoạch. |
| Kiến trúc/IT/tích hợp | Đánh giá giải pháp, hệ thống phụ thuộc, bảo mật, hiệu năng và kỹ thuật. |
| Data owner/kế toán/kho | Xác nhận dữ liệu, mapping, đối soát, số dư và quyền sử dụng. |
| Đào tạo/change lead | Xác định người dùng, tài liệu, thời gian, truyền thông và readiness. |
| Tài chính/chủ ngân sách | Xác nhận chi phí, nguồn tiền, EAC và điều kiện thương mại. |
| CCB/sponsor/ban chỉ đạo | Quyết định theo ngưỡng thẩm quyền, rủi ro và ảnh hưởng toàn dự án. |
| Đối tác triển khai | Cung cấp ước tính, phương án, deliverable, kiểm thử và trách nhiệm theo SOW. |

Không phải mọi CR đều cần toàn bộ vai trò ký. PM xác định người tham vấn và người phê duyệt theo miền tác động, nhưng **chủ ngân sách phải chấp thuận chi phí**, **data owner phải xác nhận dữ liệu**, và **process owner phải chấp nhận thay đổi nghiệp vụ** thuộc trách nhiệm của họ.

### 12.2. CR khẩn cấp

Quy trình khẩn cấp chỉ áp dụng khi chờ quy trình thông thường có thể gây gián đoạn nghiêm trọng, rủi ro bảo mật, sai lệch tài chính hoặc không đáp ứng nghĩa vụ bắt buộc. Cần:

1. Ghi lý do khẩn cấp và hậu quả nếu chờ.
2. Chỉ rõ người có thẩm quyền phê duyệt tạm thời theo governance.
3. Giới hạn phạm vi, thời gian, người thực hiện và quyền truy cập.
4. Lưu cấu hình/bản thay đổi trước và sau, kế hoạch rollback, log và bằng chứng.
5. Thực hiện hậu kiểm, đánh giá tác động đầy đủ và phê duyệt chính thức trong thời hạn quy định.

Không dùng nhãn emergency để hợp thức hóa việc bỏ qua phê duyệt ngân sách, bảo mật, kiểm soát tài chính hoặc phân tách nhiệm vụ.

## 13. Theo dõi triển khai và đóng CR

Sau khi phê duyệt, CR phải được phân rã thành công việc có owner và mốc. Một CR không được coi là đóng khi chỉ có code/config đã triển khai.

Checklist thực hiện:

- Cập nhật yêu cầu, quy trình TO-BE, thiết kế kỹ thuật và ma trận truy vết.
- Cập nhật kế hoạch, nguồn lực, ngân sách, hợp đồng/SOW và risk register.
- Cập nhật data inventory, mapping, migration plan và reconciliation criteria.
- Cập nhật tích hợp, phân quyền, SoD, báo cáo và kiểm soát bảo mật.
- Cập nhật test case, test data, regression scope, UAT và tiêu chí nghiệm thu.
- Cập nhật tài liệu đào tạo, SOP, hướng dẫn, lịch học và helpdesk.
- Thực hiện build/release đúng môi trường, lưu phiên bản và kết quả kiểm thử.
- Xác nhận tiêu chí chấp nhận với process owner, data owner, IT và tài chính theo trách nhiệm.
- Bàn giao vận hành, cập nhật tồn đọng và đóng hành động.

### 13.1. Truy vết từ CR đến kết quả

Một CR cần liên kết hai chiều:

**CR → yêu cầu mới/sửa → quyết định thiết kế → cấu hình/code/tích hợp → dữ liệu/mapping → test case → kết quả → đào tạo → nghiệm thu → vận hành.**

Ngược lại, khi phát hiện defect hoặc sự cố sau go-live, đội vận hành có thể lần về CR đã thay đổi quy trình, phiên bản, người phê duyệt và bằng chứng kiểm thử. Dùng ID nhất quán giúp kiểm toán và xử lý sự cố không phải tìm lại lịch sử từ email.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách tránh |
|---|---|---|
| Thực hiện trước rồi mới xin duyệt. | Baseline mất ý nghĩa, khó quản lý chi phí và trách nhiệm. | Chỉ thực hiện sau quyết định, trừ quy trình khẩn cấp hợp lệ. |
| Coi mọi vấn đề là CR. | Bộ máy phê duyệt quá tải, lỗi thật bị chậm sửa. | Phân biệt clarification, defect, task và thay đổi. |
| Chỉ đánh giá số ngày phát triển. | Bỏ sót migration, regression, đào tạo và hỗ trợ. | Phân tích bốn chiều cùng tác động kỹ thuật/nghiệp vụ. |
| Chỉ tính chi phí một lần. | TCO và ngân sách vận hành thiếu. | Báo cáo recurring, license, support và upgrade. |
| Không xác định data owner. | Không ai duyệt mapping hoặc sai lệch sau chuyển đổi. | Giao owner cho từng miền dữ liệu và tiêu chí ký. |
| Không cập nhật đào tạo. | Người dùng làm theo quy trình cũ hoặc thao tác sai. | Phân tích nhóm bị ảnh hưởng và kiểm tra năng lực. |
| Phê duyệt CR nhưng không cập nhật baseline. | Đội dự án dùng tài liệu và kế hoạch khác nhau. | Cập nhật phiên bản và liên kết toàn bộ artefact. |
| CR đang chờ bị coi là đã duyệt. | Công việc vượt phạm vi hoặc chi phí chưa được chấp thuận. | Tách forecast/risk khỏi cam kết đã duyệt. |
| Đóng CR khi chỉ code xong. | Thiếu test, dữ liệu, tài liệu và bàn giao. | Đóng theo acceptance criteria và bằng chứng đầu-cuối. |

## 15. Checklist chất lượng cho mỗi change request

Trước khi trình phê duyệt:

- [ ] CR có ID, người đề xuất, lý do, phạm vi và baseline bị ảnh hưởng.
- [ ] Đã phân biệt CR với defect, clarification và công việc vốn nằm trong phạm vi.
- [ ] Có mô tả trước/sau và kết quả nghiệp vụ cần đạt.
- [ ] Tác động thời gian nêu công việc, phụ thuộc, đường găng, mốc và phương án giảm ảnh hưởng.
- [ ] Tác động chi phí tách một lần/định kỳ, nội bộ/đối tác, dự phòng, nguồn ngân sách và EAC.
- [ ] Tác động dữ liệu nêu nguồn, owner, trường/khóa, mapping, migration, đối soát và bảo mật.
- [ ] Tác động đào tạo nêu vai trò, số người, person-days, tài liệu, lịch và cách xác nhận năng lực.
- [ ] Rủi ro, phương án thay thế, điều kiện ngoại lệ và tác động hợp đồng đã được xem xét.
- [ ] Các process owner, IT/kiến trúc, data owner, tài chính và cấp có thẩm quyền đã tham gia đúng phần việc.

Trước khi đóng CR:

- [ ] Quyết định phê duyệt và baseline mới được lưu phiên bản.
- [ ] Cấu hình/phát triển/tích hợp đã triển khai đúng phạm vi.
- [ ] Dữ liệu đã chuyển đổi và đối soát theo tiêu chí.
- [ ] SIT/UAT/regression đạt; defect còn lại có owner và chấp thuận hợp lệ.
- [ ] Người dùng bị ảnh hưởng đã được đào tạo hoặc có kế hoạch bù trước khi tác nghiệp.
- [ ] Tài liệu, quyền, runbook, hỗ trợ và trách nhiệm vận hành được cập nhật.
- [ ] Bằng chứng nghiệm thu, chi phí thực tế, bài học và liên kết truy vết đã được ghi.

**Kết quả cần đạt:** một change request được kiểm soát tốt phải cho người ra quyết định thấy rõ **đổi điều gì, ảnh hưởng lịch ra sao, cần bao nhiêu chi phí, dữ liệu nào bị tác động và ai phải học quy trình mới**. Chỉ khi quyết định được phê duyệt, baseline được cập nhật, thay đổi được kiểm thử và người vận hành sẵn sàng, CR mới thực sự hoàn tất.
