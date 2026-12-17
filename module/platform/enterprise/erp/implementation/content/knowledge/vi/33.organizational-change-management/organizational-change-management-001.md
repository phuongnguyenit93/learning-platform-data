# Phân tích stakeholder và mức tác động tới từng nhóm

## 1. Mục tiêu: hiểu ai thay đổi công việc, thay đổi đến đâu và cần hỗ trợ gì

Triển khai ERP làm thay đổi cách doanh nghiệp nhận yêu cầu, phê duyệt, nhập dữ liệu, thực hiện giao dịch, theo dõi kết quả và chịu trách nhiệm về kiểm soát. Một quy trình có thể được chuẩn hóa trên hệ thống nhưng tạo ra tác động rất khác nhau giữa các nhóm. Nhân viên kho có thể phải quét mã và xác nhận từng lần di chuyển; kế toán phải làm việc với kỳ, tài khoản và đối soát; quản lý phải duyệt theo hạn mức; nhà cung cấp có thể phải gửi hóa đơn qua cổng mới; khách hàng có thể nhận thông báo và chứng từ theo cách khác.

Nếu dự án chỉ liệt kê phòng ban hoặc gửi một thông báo chung, nhóm triển khai dễ bỏ sót người chịu ảnh hưởng gián tiếp, các vai trò có quyền phê duyệt, người dùng tại ca đêm, nhân viên thời vụ, đối tác ngoài doanh nghiệp hoặc nhóm phải xử lý ngoại lệ. Hệ quả có thể là thiếu đào tạo, quy trình bị né tránh, dữ liệu nhập sai, hỗ trợ quá tải và người dùng quay lại bảng tính hoặc cách làm cũ.

Phân tích stakeholder (các bên liên quan) và mức tác động là bước xác định ai có liên quan đến thay đổi ERP, họ quan tâm điều gì, quyền ảnh hưởng ra sao, công việc nào thay đổi, mức sẵn sàng hiện tại thế nào và cần tham gia/hỗ trợ theo cách nào. Kết quả phải dẫn đến hành động cụ thể: ai được tham vấn, ai quyết định, ai cần đào tạo, ai cần truyền thông riêng, ai cần hỗ trợ tại chỗ và ai chịu trách nhiệm xử lý rủi ro.

Trong module **ERP_IMPLEMENTATION**, bài học này tập trung vào phân tích stakeholder theo từng nhóm người dùng và đánh giá tác động trong suốt quá trình lựa chọn giải pháp, thiết kế, cấu hình, kiểm thử, chuyển đổi và vận hành ERP.

Sau bài học, người học có thể:

1. Phân biệt stakeholder, người dùng bị tác động, process owner, sponsor và người ra quyết định.
2. Lập danh mục stakeholder theo quy trình, địa điểm, vai trò và hệ thống liên quan.
3. Phân nhóm theo quyền ảnh hưởng, mức quan tâm, mức tác động và mức sẵn sàng.
4. Đánh giá thay đổi về quy trình, nhiệm vụ, kỹ năng, dữ liệu, công nghệ, quyền và kiểm soát.
5. Xác định nhóm có tác động cao hoặc dễ bị bỏ sót.
6. Lập kế hoạch tham gia, truyền thông, đào tạo và hỗ trợ theo từng nhóm.
7. Đo mức sẵn sàng và mức chấp nhận thay đổi bằng chỉ số có thể kiểm chứng.
8. Cập nhật phân tích stakeholder khi phạm vi, thiết kế hoặc lịch triển khai thay đổi.

**Đầu ra cần có** là stakeholder register, stakeholder map, change impact assessment, heatmap, kế hoạch tham gia, kế hoạch truyền thông/đào tạo, change network, readiness assessment và bộ chỉ số adoption.

## 2. Khái niệm và vai trò cần phân biệt

### 2.1. Stakeholder là ai?

Stakeholder là cá nhân, nhóm hoặc tổ chức có thể ảnh hưởng đến dự án, bị ảnh hưởng bởi dự án hoặc quan tâm đến kết quả của dự án. Trong triển khai ERP, stakeholder không chỉ là người đăng nhập hệ thống:

- Nhân viên trực tiếp tạo, sửa, duyệt hoặc xử lý giao dịch.
- Quản lý chịu trách nhiệm kết quả và phân bổ nguồn lực.
- Process owner và data owner.
- IT, security, integration, support và đội vận hành.
- Ban điều hành, sponsor, steering committee.
- Kiểm toán nội bộ, kiểm soát nội bộ, pháp chế và tuân thủ.
- Nhà cung cấp, khách hàng, đơn vị vận tải, ngân hàng và đối tác tích hợp.
- Nhân viên tại địa điểm, ca làm hoặc đơn vị chịu ảnh hưởng từ cutover.

### 2.2. Người dùng bị tác động không đồng nghĩa người có quyền quyết định

Một nhân viên kho có thể chịu tác động lớn vì mọi thao tác nhập/xuất đều thay đổi, nhưng không có quyền phê duyệt ngân sách dự án. CFO có quyền ảnh hưởng cao nhưng có thể không thao tác hằng ngày. Hai người cần cách tham gia khác nhau.

### 2.3. Các vai trò quản trị thay đổi

| Vai trò | Trách nhiệm chính |
|---|---|
| Executive sponsor | Bảo trợ, định hướng, tháo gỡ xung đột và cấp nguồn lực |
| Steering committee | Quyết định phạm vi, ưu tiên, rủi ro và các mốc lớn |
| Business/process owner | Chịu trách nhiệm thiết kế và kết quả quy trình |
| Change lead/OCM lead | Điều phối phân tích tác động, truyền thông, đào tạo, readiness và adoption |
| Change champion/super user | Kết nối dự án với nhóm người dùng, phản hồi và hỗ trợ tại chỗ |
| People manager | Giải thích thay đổi cho đội, sắp xếp thời gian và theo dõi mức sẵn sàng |
| End user | Thực hiện công việc mới và phản hồi về khả năng sử dụng |
| IT/system owner | Đảm bảo hệ thống, quyền, tích hợp và hỗ trợ kỹ thuật |
| Data owner/steward | Chịu trách nhiệm chất lượng và quy tắc dữ liệu |
| External partner owner | Quản lý thay đổi cần phối hợp với khách hàng/nhà cung cấp/đối tác |

Một người có thể giữ nhiều vai trò trong tổ chức nhỏ, nhưng phải ghi rõ trách nhiệm và tránh để cùng một người tự quyết định, thực hiện và xác nhận các kiểm soát trọng yếu.

### 2.4. Stakeholder map không phải sơ đồ tổ chức

Sơ đồ tổ chức cho biết quan hệ báo cáo. Stakeholder map phải cho biết quan hệ với thay đổi: ai chịu ảnh hưởng, ai có thể thúc đẩy hoặc cản trở, ai cần được tham vấn, ai có quyền quyết định và ai cung cấp bằng chứng. Một nhóm liên phòng ban hoặc đối tác ngoài doanh nghiệp có thể không xuất hiện trên sơ đồ tổ chức nhưng vẫn là stakeholder quan trọng.

## 3. Vì sao mức tác động khác nhau giữa các nhóm

### 3.1. Cùng một hệ thống, công việc thay đổi khác nhau

ERP có thể dùng một quy trình chuẩn nhưng:

- Nhân viên kho thao tác bằng thiết bị quét, vị trí, lot và trạng thái tồn.
- AP Clerk xử lý invoice, match PO/GR, exception và kỳ kế toán.
- Buyer theo dõi PR/PO, hạn mức và phê duyệt.
- Sales xử lý order, credit hold, delivery và invoice.
- Quản lý duyệt theo dashboard và ủy quyền.
- IT vận hành interface, job, role và incident.

Không thể dùng một khóa đào tạo hoặc một thông điệp duy nhất cho tất cả các nhóm.

### 3.2. Tác động có thể trực tiếp hoặc gián tiếp

- **Trực tiếp:** thao tác, quy trình, quyền hoặc công cụ của nhóm thay đổi.
- **Gián tiếp:** đầu ra, thời điểm hoặc trách nhiệm bàn giao thay đổi dù nhóm không dùng ERP trực tiếp.
- **Phụ thuộc:** nhóm chỉ có thể làm việc khi một nhóm/hệ thống khác cung cấp dữ liệu đúng hạn.
- **Bên ngoài:** khách hàng hoặc nhà cung cấp phải thay đổi cách gửi/nhận thông tin.

Ví dụ, nhân viên bán hàng có thể không nhập phiếu kho nhưng cần biết trạng thái tồn khả dụng và thời gian giao hàng mới. Nếu kho thay đổi cách xác nhận shipment, Sales phải điều chỉnh cách cam kết với khách.

### 3.3. Tác động không chỉ là số lượng thao tác

Một thay đổi ít bước nhưng làm tăng trách nhiệm kiểm soát, quyền ký hoặc hậu quả sai sót có thể có tác động cao. Ngược lại, thay đổi giao diện thường xuyên nhưng không đổi trách nhiệm có thể có tác động vừa phải. Cần xét mức thay đổi, tần suất, độ phức tạp, hậu quả, mức tự chủ và khả năng hỗ trợ.

### 3.4. Mức sẵn sàng khác mức tác động

Nhóm chịu tác động cao có thể rất sẵn sàng nếu đã tham gia thiết kế và có năng lực phù hợp. Nhóm chịu tác động vừa phải có thể chưa sẵn sàng vì thiếu thời gian, không tin tưởng dự án hoặc không có thiết bị. Vì vậy, không dùng một điểm “impact” để thay cho “readiness”.

## 4. Xác định phạm vi thay đổi trước khi lập stakeholder list

### 4.1. Mô tả thay đổi đích

Trước khi phỏng vấn stakeholder, dự án cần có mô tả đủ rõ:

- Vì sao doanh nghiệp triển khai hoặc thay đổi ERP.
- Quy trình và đơn vị nào thuộc phạm vi.
- Hệ thống hiện tại và hệ thống đích.
- Quy trình nào được chuẩn hóa, loại bỏ hoặc bổ sung.
- Dữ liệu nào được chuyển đổi và ai sở hữu.
- Quyền, kiểm soát và approval nào thay đổi.
- Địa điểm, ca làm và đối tác nào bị ảnh hưởng.
- Mốc triển khai, cutover và hỗ trợ sau go-live.

Nếu phạm vi còn đang thay đổi, ghi giả định và phiên bản. Không coi danh sách stakeholder là cố định từ đầu dự án.

### 4.2. Lập change inventory

Chia thay đổi theo nhóm:

| Nhóm thay đổi | Câu hỏi |
|---|---|
| Process | Quy trình, điểm bàn giao và ngoại lệ nào thay đổi? |
| Role/responsibility | Ai làm, ai duyệt, ai chịu trách nhiệm cuối? |
| Skill/behavior | Người dùng phải học hoặc thực hiện hành vi mới nào? |
| Data | Mã, định nghĩa, nguồn, chất lượng và quyền dữ liệu thay đổi ra sao? |
| Technology | ERP, thiết bị, interface, báo cáo hoặc kênh truy cập nào thay đổi? |
| Control/compliance | Approval, SoD, audit, thuế hoặc kiểm soát nào thay đổi? |
| Organization | Cơ cấu, vị trí, ca làm hoặc mô hình hỗ trợ thay đổi ra sao? |
| External relationship | Khách hàng, nhà cung cấp, ngân hàng hoặc đối tác cần làm gì khác? |

### 4.3. Xác định trạng thái hiện tại và trạng thái đích

Mỗi thay đổi cần mô tả:

- **As-is:** ai đang làm gì, bằng công cụ nào, theo quy tắc nào.
- **To-be:** ai sẽ làm gì, trong hệ thống nào, theo kiểm soát nào.
- **Gap:** kiến thức, quyền, dữ liệu, công cụ hoặc nguồn lực còn thiếu.
- **Transition:** thay đổi được đưa vào khi nào, cách xử lý giao dịch đang mở và hỗ trợ ra sao.

Nếu chỉ mô tả trạng thái đích mà không hiểu cách làm hiện tại, dự án có thể bỏ qua công việc ngoài quy trình, bảng tính phụ, phê duyệt không chính thức hoặc phụ thuộc vào một cá nhân.

## 5. Nhận diện stakeholder theo nhiều chiều

### 5.1. Theo quy trình end-to-end

Đi qua các quy trình chính:

- Procure-to-pay: yêu cầu mua, PO, nhận hàng, AP, thanh toán.
- Order-to-cash: báo giá, đơn bán, giao hàng, hóa đơn, thu tiền.
- Record-to-report: journal, subledger, GL, close, consolidation.
- Inventory/warehouse: nhận, put-away, pick, ship, transfer, count.
- Plan-to-produce: kế hoạch, nguyên vật liệu, sản xuất, chất lượng.
- Hire-to-retire/payroll: nhân sự, thời gian, lương và quyền truy cập.
- Project/service: ngân sách, milestone, nghiệm thu và billing.

Ở mỗi bước, hỏi ai khởi tạo, ai xử lý, ai duyệt, ai nhận đầu ra, ai xử lý ngoại lệ và ai chịu trách nhiệm khi dữ liệu sai.

### 5.2. Theo địa điểm và ca làm

Liệt kê:

- Trụ sở và văn phòng chi nhánh.
- Nhà máy, kho, trung tâm phân phối và điểm bán.
- Ca ngày, ca đêm, cuối tuần và ca luân phiên.
- Nhân viên hiện trường hoặc làm việc từ xa.
- Đơn vị thuê ngoài, nhân viên thời vụ và đối tác vận hành.

Một nhóm nhỏ ở kho xa có thể bị ảnh hưởng rất lớn nhưng dễ bị bỏ sót nếu chỉ phỏng vấn trưởng phòng tại trụ sở.

### 5.3. Theo vai trò dữ liệu và kiểm soát

Nhận diện:

- Data owner, data steward và người nhập liệu.
- Người duyệt master data.
- Người tạo, sửa, approve, post và release.
- Người quản lý kỳ kế toán, bank account và quyền đặc biệt.
- Người làm reconciliation, báo cáo và kiểm toán.

Nhóm không thao tác thường xuyên vẫn có thể chịu tác động lớn nếu trách nhiệm phê duyệt hoặc kiểm soát thay đổi.

### 5.4. Theo đối tác bên ngoài

Kiểm tra những đối tác cần:

- Đổi định dạng PO, invoice hoặc ASN.
- Sử dụng supplier/customer portal.
- Gửi hoặc nhận EDI/API/file.
- Cập nhật thông tin vận tải, giao nhận hoặc lịch giao.
- Thay đổi quy trình xác nhận thanh toán/đối soát.

Ghi rõ owner nội bộ chịu trách nhiệm quản lý từng đối tác; không để thay đổi ngoài doanh nghiệp không có đầu mối.

### 5.5. Tìm nhóm ít tiếng nói

Ngoài phỏng vấn quản lý, cần kiểm tra nhóm có thể ít được tham gia:

- Nhân viên mới, nhân viên thời vụ.
- Người dùng ít dùng máy tính hoặc cần hỗ trợ tiếp cận.
- Nhân viên ca đêm và địa điểm xa.
- Nhóm xử lý ngoại lệ hoặc giao dịch ít gặp.
- Người làm công việc nhập liệu lặp lại.
- Đối tác nhỏ không có đội IT riêng.

Không suy đoán năng lực hoặc thái độ dựa trên tuổi, giới, vị trí hay đặc điểm cá nhân. Hãy hỏi về điều kiện công việc, công cụ và hỗ trợ thực tế.

## 6. Phân nhóm stakeholder theo quyền ảnh hưởng và mức quan tâm

### 6.1. Ma trận power–interest

Ma trận power–interest giúp xác định cách quản lý quan hệ:

| Nhóm | Đặc điểm | Cách làm việc |
|---|---|---|
| Power cao, interest cao | Có quyền quyết định và quan tâm trực tiếp | Manage closely: tham gia quyết định, review định kỳ, tháo gỡ nhanh |
| Power cao, interest thấp | Có quyền ảnh hưởng nhưng ít tham gia hằng ngày | Keep satisfied: cập nhật ngắn gọn, nêu rủi ro và quyết định cần thiết |
| Power thấp, interest cao | Bị ảnh hưởng trực tiếp, cần được lắng nghe | Keep informed: tham vấn, thử nghiệm, đào tạo và phản hồi hai chiều |
| Power thấp, interest thấp | Ít liên quan trực tiếp | Monitor: cập nhật khi phạm vi hoặc tác động thay đổi |

“Power” không chỉ là chức danh. Một key user có thể có ảnh hưởng thực tế lớn nhờ kiến thức quy trình; một đối tác logistics có thể quyết định khả năng giao nhận; một data steward có thể nắm dữ liệu không ai khác hiểu.

### 6.2. Không dùng ma trận để bỏ qua người có tác động cao

Ma trận power–interest hỗ trợ chọn cách tham gia, nhưng không thay thế phân tích tác động. Người có quyền ảnh hưởng thấp vẫn cần được đào tạo và hỗ trợ nếu công việc thay đổi mạnh.

### 6.3. Phân nhóm theo mức tác động và mức sẵn sàng

| Tác động | Sẵn sàng | Hành động ưu tiên |
|---|---|---|
| Cao | Cao | Dùng làm champion, pilot user và người hướng dẫn đồng nghiệp |
| Cao | Thấp | Ưu tiên tham vấn, quản lý lo ngại, đào tạo thực hành và hỗ trợ sát |
| Thấp/vừa | Cao | Cập nhật theo mốc, chuẩn bị khi có thay đổi |
| Thấp/vừa | Thấp | Tìm nguyên nhân thiếu sẵn sàng; hỗ trợ theo nhu cầu và theo dõi |

Mức sẵn sàng không phải đánh giá tính cách. Nó phản ánh điều kiện hiện tại: hiểu biết, kỹ năng, thời gian, niềm tin, nguồn lực, thiết bị và hỗ trợ của quản lý.

## 7. Đánh giá mức tác động tới từng nhóm

### 7.1. Các chiều tác động

Đánh giá tối thiểu các chiều sau:

1. **Quy trình:** bước làm, điểm bàn giao, SLA và ngoại lệ thay đổi ra sao?
2. **Nhiệm vụ/trách nhiệm:** công việc nào được thêm, bỏ, chuyển giao hoặc tập trung?
3. **Kỹ năng:** người dùng phải học thao tác, quy tắc hoặc phân tích nào?
4. **Dữ liệu:** mã, định nghĩa, chất lượng, thời điểm nhập và ownership thay đổi thế nào?
5. **Công nghệ:** ERP, thiết bị, giao diện, báo cáo, mobile hoặc interface nào mới?
6. **Quyền và kiểm soát:** role, approval, SoD, audit và quyền override thay đổi ra sao?
7. **Tổ chức và nơi làm việc:** địa điểm, ca làm, phân công, khối lượng và cơ chế hỗ trợ có đổi không?
8. **KPI và trách nhiệm kết quả:** chỉ tiêu, cách đo và trách nhiệm giải trình có thay đổi không?
9. **Quan hệ bên ngoài:** khách hàng/nhà cung cấp cần đổi cách gửi/nhận dữ liệu hoặc chứng từ không?

### 7.2. Mức độ tác động theo chiều

Có thể dùng thang 1–5:

| Điểm | Mô tả |
|---:|---|
| 1 | Hầu như không thay đổi; chỉ cần biết thông tin |
| 2 | Thay đổi nhỏ; có thể tự thích nghi sau hướng dẫn ngắn |
| 3 | Thay đổi vừa; cần đào tạo và điều chỉnh một số công việc |
| 4 | Thay đổi lớn; cần đào tạo thực hành, hỗ trợ và điều chỉnh nguồn lực |
| 5 | Thay đổi rất lớn; thay đổi trách nhiệm/kiểm soát cốt lõi hoặc có rủi ro vận hành cao |

Điểm cần đi kèm mô tả bằng chứng. Không chấm 5 chỉ vì người đánh giá “cảm thấy quan trọng”.

### 7.3. Trọng số và cách tính

Nếu cần tổng hợp, dự án có thể đặt trọng số theo mục tiêu. Ví dụ:

- Quy trình: 20%.
- Nhiệm vụ/trách nhiệm: 15%.
- Kỹ năng: 15%.
- Dữ liệu: 10%.
- Công nghệ: 10%.
- Quyền/kiểm soát: 15%.
- Tổ chức/KPI/đối tác: 15%.

Điểm tác động tổng hợp:

\[
\text{Impact score} = \sum_{i=1}^{n}(\text{Điểm chiều }i \times \text{Trọng số }i)
\]

Nếu trọng số tổng bằng 100%, điểm tổng vẫn nằm trong thang 1–5. Có thể phân loại tham khảo: dưới 2 là thấp, từ 2 đến dưới 3 là vừa, từ 3 đến dưới 4 là cao, từ 4 trở lên là rất cao. Tổ chức phải điều chỉnh ngưỡng phù hợp và không để điểm trung bình che một chiều có rủi ro đặc biệt cao.

**Ví dụ tính điểm cho AP/AR:** quy trình 5, nhiệm vụ/trách nhiệm 4, kỹ năng 4, dữ liệu 4, công nghệ 3, quyền/kiểm soát 5, tổ chức/KPI/đối tác 3. Điểm tổng:

\[
5(0,20)+4(0,15)+4(0,15)+4(0,10)+3(0,10)+5(0,15)+3(0,15)=4,10
\]

Theo ngưỡng minh họa trên, impact ở mức rất cao. Nếu readiness của nhóm chỉ ở mức 2/5, nhóm cần được ưu tiên tham vấn, thực hành, hỗ trợ và kiểm tra năng lực trước go-live. Điểm này là ví dụ phương pháp; phải dùng dữ liệu đánh giá thực tế của dự án.

### 7.4. Cờ tác động trọng yếu

Ngoài điểm tổng, đánh dấu riêng nếu có:

- Thay đổi quyền phê duyệt hoặc trách nhiệm ký.
- Thay đổi ghi nhận tài chính, kỳ kế toán hoặc kiểm soát thuế.
- Thay đổi quyền truy cập dữ liệu nhạy cảm.
- Thay đổi an toàn kho, sản xuất hoặc vận hành hiện trường.
- Phụ thuộc interface có thể dừng hoạt động.
- Thay đổi điều khoản hoặc nghĩa vụ với đối tác.

Một nhóm có điểm tổng 2,8 nhưng cờ tác động trọng yếu về thanh toán vẫn cần kiểm soát và đào tạo chuyên biệt.

### 7.5. Đánh giá mức sẵn sàng riêng

Đánh giá readiness theo các yếu tố:

- Nhận thức: biết vì sao cần thay đổi.
- Hiểu biết: biết công việc mới và lợi ích/tác động.
- Năng lực: có kỹ năng để thực hiện.
- Mong muốn tham gia: sẵn sàng thử và áp dụng.
- Nguồn lực: có thời gian, thiết bị, tài liệu và hỗ trợ.
- Lãnh đạo: quản lý trực tiếp ủng hộ và làm gương.

Có thể chấm từng yếu tố 1–5, nhưng cần phân biệt khảo sát tự đánh giá với năng lực đã được chứng minh qua bài thực hành.

## 8. Mẫu stakeholder register và change impact assessment

### 8.1. Trường thông tin cần lưu

| Trường | Mục đích |
|---|---|
| Stakeholder ID/group | Định danh nhóm hoặc đại diện |
| Function/location/shift | Phòng ban, địa điểm, ca |
| Process/system | Quy trình và hệ thống liên quan |
| Role/persona | Vai trò công việc |
| Power/interest | Khả năng ảnh hưởng và mức quan tâm |
| Change description | Nội dung thay đổi cụ thể |
| Current/to-be | Cách làm hiện tại và cách làm mới |
| Impact dimensions/scores | Điểm và bằng chứng theo chiều |
| Readiness/gaps | Mức sẵn sàng và thiếu hụt |
| Concerns/dependencies | Lo ngại và phụ thuộc |
| Engagement action | Cách tham gia/tham vấn |
| Communication/training | Thông điệp và đào tạo cần thiết |
| Owner/due date | Người chịu trách nhiệm và thời hạn |
| Status/evidence | Tiến độ và bằng chứng hoàn thành |

### 8.2. Ví dụ stakeholder register

| Nhóm | Thay đổi chính | Power/Interest | Impact | Readiness ban đầu | Hành động |
|---|---|---|---:|---|---|
| Ban tài chính | Close theo workflow, đối soát subledger–GL, dashboard mới | Cao/Cao | 4 | 3 | Tham gia design authority, review close rehearsal |
| AP/AR | Invoice, payment, receipt và exception trong ERP | Vừa/Cao | 5 | 2 | Workshop theo vai trò, sandbox, coaching tại chỗ |
| Kho K01 | Quét HU/lot/location, xác nhận movement theo thời gian thực | Vừa/Cao | 5 | 2 | Pilot theo ca, đào tạo thiết bị, floor support |
| Mua hàng | PR/PO, vendor hold, approval limit | Vừa/Cao | 4 | 3 | Mô phỏng tình huống và cập nhật DoA |
| Sales | Credit check, giao nhiều đợt, invoice/return | Vừa/Cao | 4 | 3 | UAT scenario và hướng dẫn xử lý ngoại lệ |
| Quản lý chi nhánh | Theo dõi KPI, phê duyệt và phân bổ nguồn lực | Cao/Vừa | 3 | 3 | Briefing quản lý, dashboard và escalation |
| IT support | Role, interface, job, incident và support model | Cao/Cao | 4 | 3 | Runbook, training kỹ thuật, hypercare |
| Nhà cung cấp | Định dạng PO/invoice và xác nhận giao hàng | Thấp/Cao | 3 | 2 | Thông báo theo đối tác, test kết nối và tài liệu |

Các điểm trong bảng là ví dụ minh họa, không phải kết quả đánh giá của một doanh nghiệp cụ thể. Khi áp dụng, phải phỏng vấn nhóm, xác minh dữ liệu và ghi người đánh giá.

### 8.3. Change impact heatmap

Heatmap giúp nhìn nhanh nhóm nào cần ưu tiên. Ví dụ:

| Nhóm | Process | Role | Skill | Data/tech | Control | Tổng quan |
|---|---:|---:|---:|---:|---:|---|
| AP/AR | 5 | 4 | 4 | 4 | 5 | Rất cao |
| Kho | 5 | 4 | 5 | 5 | 4 | Rất cao |
| Mua hàng | 4 | 4 | 3 | 3 | 4 | Cao |
| Sales | 4 | 3 | 3 | 4 | 4 | Cao |
| Quản lý chi nhánh | 3 | 3 | 2 | 3 | 3 | Vừa |
| Nhà cung cấp | 3 | 2 | 2 | 4 | 2 | Vừa |

Không dùng heatmap thay cho hồ sơ chi tiết. Mỗi điểm cao phải truy được tới thay đổi và hành động hỗ trợ cụ thể.

## 9. Phân tích tác động theo nhóm chức năng ERP

### 9.1. Tài chính và kế toán

Thay đổi có thể gồm:

- AP/AR xử lý invoice, payment, receipt và open items trong ERP.
- GL chuyển từ nhập journal rời rạc sang workflow, validation và period control.
- Kế toán kho đối chiếu quantity/valuation với GL.
- Finance Controller review dashboard, exception và close checklist.
- Quyền tạo, sửa, approve, post, release và reverse được phân tách.

Tác động thường nằm ở trách nhiệm kiểm soát, thời điểm cutoff, chất lượng master data, quy tắc tài khoản và khả năng giải thích số liệu. Cần phỏng vấn người làm close, người xử lý ngoại lệ và người phê duyệt, không chỉ trưởng phòng.

### 9.2. Mua hàng và quản lý nhà cung cấp

Thay đổi có thể gồm:

- PR/PO và approval limit chuyển vào workflow.
- Vendor onboarding và thay đổi bank details có xác minh.
- Match PO–GR–invoice và xử lý GR/IR.
- Theo dõi vendor hold, hợp đồng, điều khoản và đánh giá nhà cung cấp.
- Supplier portal hoặc interface thay đổi cách gửi/nhận PO, ASN, invoice.

Nhóm này cần hiểu quyền mua mới, quyền tiếp tục PO cũ, payment hold và trách nhiệm cập nhật master data. Nhà cung cấp có thể cần hướng dẫn riêng theo năng lực kết nối.

### 9.3. Kho, vận tải và sản xuất

Thay đổi có thể gồm:

- Quản lý warehouse/location, lot/serial, HU và stock status.
- Quét barcode/RFID và xác nhận movement gần thời gian thực.
- Quản lý pick, pack, ship, return và cycle count.
- Kết nối WMS, cân xe, thiết bị cầm tay hoặc hệ thống vận tải.
- Ghi nhận production order, material issue, output và quality status.

Tác động liên quan đến thiết bị, bố trí thao tác, mạng tại kho, ca làm, an toàn, thời gian dừng và trách nhiệm xác nhận số lượng. Phải thử tại hiện trường và theo từng ca, không chỉ đào tạo trong phòng họp.

### 9.4. Bán hàng và dịch vụ khách hàng

Thay đổi có thể gồm:

- Quản lý quotation, sales order, credit check và pricing.
- ATP/available stock và cam kết ngày giao.
- Giao một phần/nhiều đợt và lập invoice.
- Return, credit note, refund và complaint.
- Customer portal, EDI hoặc thông báo trạng thái.

Sales cần hiểu tác động của credit hold, stock visibility và điều kiện release. Customer service cần biết khi nào có thể hứa giao, nhận trả hoặc điều chỉnh hóa đơn.

### 9.5. Nhân sự và quản lý

HR có thể thay đổi cách quản lý user lifecycle, org structure, cost center và dữ liệu nhân sự. Quản lý trực tiếp phải phân bổ thời gian học, theo dõi mức sẵn sàng và xử lý vấn đề năng lực. Nếu ERP ảnh hưởng đến cách đo KPI hoặc trách nhiệm công việc, cần giải thích rõ cách dữ liệu được dùng và ai có quyền xem.

### 9.6. IT, dữ liệu và hỗ trợ

IT/support có thể chuyển từ xử lý thủ công sang quản lý interface, monitoring, role, job, release và incident. Data team phải quản lý mapping, data quality và lineage. Service desk cần phân loại ticket theo quy trình, role, dữ liệu, interface hay lỗi sản phẩm để chuyển đúng owner.

### 9.7. Khách hàng, nhà cung cấp và đối tác

Đối tác có thể bị ảnh hưởng bởi:

- Mã đối tác, mã hàng hoặc định dạng chứng từ mới.
- Lịch gửi PO, ASN, invoice, payment advice hoặc statement.
- Portal/API/EDI và cơ chế xác thực.
- Cutoff, lịch giao, điều kiện nhận hàng và đầu mối hỗ trợ.

Đối tác cần thời gian chuẩn bị và kiểm thử. Không thông báo thay đổi sát ngày cutover nếu đối tác cần sửa hệ thống hoặc quy trình nội bộ.

## 10. Lập kế hoạch tham gia stakeholder

### 10.1. Tham gia phải có mục đích và đầu ra

Mỗi hoạt động tham gia nên ghi:

- Nhóm/đại diện tham gia.
- Mục tiêu cần đạt.
- Câu hỏi hoặc quyết định cần giải quyết.
- Tài liệu/phiên bản dùng để thảo luận.
- Người điều phối và người ghi nhận.
- Kết quả, quyết định, action và owner.

Không tổ chức workshop chỉ để “cập nhật thông tin” nếu chưa xác định người nghe cần biết hoặc làm gì sau đó.

### 10.2. Các hình thức tham gia

| Hình thức | Khi dùng | Đầu ra |
|---|---|---|
| Interview | Tìm hiểu công việc, phụ thuộc và ngoại lệ | Process/impact notes |
| Workshop | Thiết kế quy trình và giải quyết khác biệt | Quyết định và action |
| Focus group | Tìm hiểu trải nghiệm của một persona/địa điểm | Insight theo nhóm |
| Observation/shadowing | Hiểu thao tác thực tế tại kho/hiện trường | As-is workflow và pain points |
| Prototype walkthrough | Kiểm tra hiểu biết và phản hồi sớm | Design feedback |
| Pilot | Thử quy trình với nhóm/địa điểm giới hạn | Kết quả, issue và lesson learned |
| UAT | Xác nhận quy trình đã cấu hình | Test evidence và sign-off |
| Readiness review | Kiểm tra điều kiện trước cutover | Readiness gaps và action |

### 10.3. Tham vấn đúng người

Với quy trình có nhiều ca hoặc địa điểm, không chỉ chọn một key user ở trụ sở. Chọn đại diện có kinh nghiệm, người mới, người xử lý ngoại lệ, người dùng thiết bị và quản lý trực tiếp. Nếu ý kiến khác nhau, ghi rõ bối cảnh thay vì lấy ý kiến đa số làm kết luận mặc định.

### 10.4. Khép vòng phản hồi

Mỗi phản hồi cần được phân loại:

- Thay đổi thiết kế cần xem xét.
- Lỗi cấu hình hoặc defect.
- Thiếu đào tạo/tài liệu.
- Quy định nghiệp vụ chưa rõ.
- Rủi ro hoặc phụ thuộc cần quản lý.
- Đề xuất ngoài phạm vi.

Người gửi phản hồi cần nhận thông tin về quyết định và lý do. Nếu không thể đáp ứng, giải thích tác động và phương án thay thế; không để phản hồi biến mất sau workshop.

## 11. Kế hoạch truyền thông theo nhóm

### 11.1. Nguyên tắc

Truyền thông thay đổi cần trả lời:

1. Vì sao doanh nghiệp thay đổi?
2. Điều gì sẽ thay đổi và điều gì không thuộc phạm vi?
3. Nhóm/người nhận sẽ bị ảnh hưởng ra sao?
4. Khi nào thay đổi có hiệu lực?
5. Người nhận cần chuẩn bị hoặc hành động gì?
6. Hỏi ở đâu và ai hỗ trợ?

Thông điệp cần nhất quán nhưng có thể khác mức chi tiết theo nhóm. Sponsor cần thông tin về quyết định và rủi ro; nhân viên kho cần biết thao tác, thiết bị, lịch đào tạo và hỗ trợ tại ca.

### 11.2. Communication matrix

| Nhóm | Thông điệp trọng tâm | Kênh | Thời điểm | Owner |
|---|---|---|---|---|
| Ban điều hành | Lý do, lợi ích, rủi ro, quyết định và tiến độ | Steering update | Theo mốc | Sponsor/PM |
| Quản lý phòng ban | Tác động, nguồn lực, KPI và trách nhiệm | Manager briefing | Design, UAT, cutover | Change lead |
| AP/AR | Quy trình invoice/payment/receipt và exception | Workshop, email, LMS | Trước UAT và go-live | Finance owner |
| Kho theo ca | Thiết bị, thao tác, vị trí và lịch hỗ trợ | Toolbox talk, poster, demo có hướng dẫn | Trước từng ca go-live | Warehouse lead |
| Sales/CS | Credit, delivery, return và thông tin khách | Workshop, job aid | Trước UAT | Sales owner |
| IT/support | Interface, role, incident, runbook | Technical briefing | Build, cutover | IT owner |
| Nhà cung cấp | Định dạng, portal, lịch và đầu mối hỗ trợ | Supplier notice, webinar, test | Sớm trước cutover | Procurement |

### 11.3. Lịch truyền thông

Không gửi mọi thông tin cùng lúc. Lập nhịp:

- Awareness: thông báo lý do, mục tiêu và phạm vi.
- Understanding: giải thích tác động tới nhóm và quy trình.
- Preparation: lịch đào tạo, dữ liệu, thiết bị và hành động cần hoàn tất.
- Go-live: hướng dẫn ngắn, kênh hỗ trợ và thông báo trạng thái.
- Hypercare: cập nhật vấn đề phổ biến, workaround được duyệt và tiến độ xử lý.
- Sustainment: chia sẻ kết quả adoption, thay đổi quy trình và bài học.

### 11.4. Đo hiệu quả truyền thông

Không chỉ đo số email đã gửi. Có thể đo:

- Tỷ lệ nhóm mục tiêu đã nhận thông tin.
- Tỷ lệ người dùng hiểu được việc cần làm qua khảo sát ngắn.
- Số câu hỏi được giải đáp trong SLA.
- Số người tham gia briefing/đào tạo.
- Tỷ lệ action chuẩn bị hoàn tất.
- Các hiểu nhầm hoặc thông điệp cần điều chỉnh.

## 12. Xử lý lo ngại và phản kháng thay đổi

### 12.1. Phản kháng có thể là tín hiệu của vấn đề thật

Người dùng có thể lo:

- Mất quyền chủ động hoặc thay đổi trách nhiệm.
- Tăng thao tác hoặc giảm tốc độ xử lý.
- Bị đo lường chặt hơn hoặc lộ sai sót cũ.
- Dữ liệu không chính xác làm ảnh hưởng đánh giá công việc.
- Thiếu thời gian vừa làm vừa học.
- Hệ thống mới chưa ổn định hoặc không phù hợp điều kiện hiện trường.
- Vai trò hoặc cơ hội nghề nghiệp thay đổi.

Không gắn nhãn người phản hồi là “chống đối” trước khi hiểu nguyên nhân. Một số phản ánh chỉ ra thiết kế chưa phù hợp, dữ liệu chưa sẵn sàng hoặc nguồn lực thiếu.

### 12.2. Phân loại nguyên nhân

| Nguyên nhân | Cách xử lý |
|---|---|
| Chưa hiểu lý do | Giải thích mục tiêu, tác động và bằng chứng |
| Chưa biết cách làm | Đào tạo theo vai trò và thực hành |
| Thiếu năng lực/thiết bị | Bổ sung hướng dẫn, thiết bị hoặc hỗ trợ |
| Không đồng ý quy trình | Workshop với process owner và quyết định rõ |
| Lo ngại quyền/KPI | Giải thích governance, dữ liệu và cách đo |
| Thiết kế chưa đáp ứng | Ghi issue/defect, đánh giá và ưu tiên |
| Quá tải công việc | Điều chỉnh lịch, nhân lực và phân công |
| Thiếu tin tưởng | Lắng nghe, phản hồi minh bạch và thực hiện cam kết |

### 12.3. Cách trao đổi

- Hỏi điều gì cụ thể khiến công việc khó hơn.
- Quan sát thao tác thay vì chỉ hỏi cảm nhận.
- Xác nhận vấn đề và tác động.
- Phân biệt điều có thể sửa ngay với điều cần quyết định.
- Đưa ra owner và thời hạn phản hồi.
- Thông báo kết quả và lý do nếu không thay đổi thiết kế.

### 12.4. Không ép buộc sự đồng thuận hình thức

Điểm danh tham gia, ký nhận email hoặc hoàn tất khóa học không chứng minh người dùng đã sẵn sàng. Cần quan sát khả năng thực hiện, kiểm tra kiến thức, ghi nhận câu hỏi và đánh giá readiness thực tế.

## 13. Phân tích nhu cầu đào tạo theo persona

### 13.1. Từ tác động đến năng lực cần có

Mỗi nhóm cần trả lời:

- Công việc nào mới hoặc thay đổi?
- Người dùng cần biết quy tắc nào?
- Thao tác nào phải thực hiện trên ERP?
- Quyết định/kiểm soát nào họ phải tuân thủ?
- Ngoại lệ nào họ cần nhận diện và chuyển đúng owner?
- Hậu quả nào xảy ra nếu làm sai?

Đào tạo nên dựa trên nhiệm vụ và tình huống, không chỉ theo danh sách module ERP.

### 13.2. Ma trận nhu cầu đào tạo

| Persona | Năng lực cần đạt | Hình thức |
|---|---|---|
| Buyer | Tạo PR/PO, kiểm tra ngân sách, xử lý PO mở và vendor hold | Thực hành theo tình huống |
| AP Clerk | Nhập invoice, match PO/GR, xử lý duplicate và exception | Sandbox, job aid |
| AP Approver | Review chứng từ, hạn mức, bằng chứng và conflict | Case-based workshop |
| Warehouse Receiver | Quét HU/lot, nhận nhiều đợt, xử lý hàng chờ kiểm | Thực hành tại kho theo ca |
| Picker/Dispatcher | Pick, pack, ship, replay và xử lý partial delivery | Mô phỏng thao tác |
| Sales/CS | Credit check, delivery, return, credit note | Scenario workshop |
| Finance Controller | Close, reconciliation, dashboard và exception review | Workshop và rehearsal |
| Manager | Approval, delegation, KPI và readiness | Manager briefing |
| IT/Support | Role, interface, monitoring, incident và recovery | Technical lab/runbook |

### 13.3. Đánh giá năng lực sau đào tạo

Kết hợp:

- Quiz hoặc kiểm tra hiểu biết.
- Bài thực hành trong sandbox.
- Quan sát thao tác và kết quả.
- Xử lý một tình huống ngoại lệ.
- Xác nhận của quản lý hoặc trainer.

Không chỉ dùng tỷ lệ hoàn tất khóa học. Một nhân viên có thể xem hết video nhưng chưa biết xử lý giao dịch bị từ chối.

### 13.4. Đào tạo theo thời điểm

- Awareness trước khi thiết kế hoàn tất.
- Role/process training khi cấu hình và test đã ổn định.
- Refresher sát ngày cutover.
- Floor coaching trong hypercare.
- Đào tạo bổ sung khi có release hoặc quy trình thay đổi.

Đào tạo quá sớm trên cấu hình chưa ổn định dễ tạo thói quen sai; đào tạo quá muộn khiến người dùng không đủ thời gian thực hành.

### 13.5. Tài liệu hỗ trợ công việc

Chuẩn bị:

- Job aid một trang cho tác vụ thường gặp.
- SOP cho quy trình và kiểm soát.
- Checklist cho close/cutover.
- Decision tree cho exception.
- Video ngắn cho thao tác lặp lại nếu phù hợp.
- FAQ và kênh phản hồi.
- Danh bạ support/escalation.

Tài liệu phải có version, owner, ngày hiệu lực và liên kết đến quy trình được duyệt.

## 14. Change champion network và hỗ trợ tại chỗ

### 14.1. Mục đích

Change champion là người kết nối nhóm dự án với người dùng tại từng chức năng/địa điểm/ca. Họ giúp:

- Chuyển thông tin hai chiều.
- Phát hiện sớm vấn đề thực tế.
- Hỗ trợ đồng nghiệp trong phạm vi được đào tạo.
- Thu thập câu hỏi và phản hồi.
- Khuyến khích tham gia UAT và đào tạo.
- Chuyển defect tới đúng owner.

Champion không thay process owner quyết định policy hoặc thay IT sửa hệ thống.

### 14.2. Chọn champion

Chọn người:

- Có hiểu biết công việc và được đồng nghiệp tin tưởng.
- Có khả năng giải thích, lắng nghe và phản hồi.
- Đại diện được địa điểm/ca/nhóm người dùng.
- Có thời gian được quản lý phân bổ.
- Sẵn sàng học và tuân thủ quy trình mới.

Không chỉ chọn quản lý hoặc người dùng giỏi công nghệ; cần có đại diện của nhóm thao tác hằng ngày.

### 14.3. Charter và thời gian

Mỗi champion cần có:

- Vai trò, phạm vi và nhiệm vụ rõ.
- Người quản lý trực tiếp bảo đảm thời gian.
- Kênh nhận thông tin và báo cáo.
- Đào tạo trước khi hỗ trợ người khác.
- Quy tắc chuyển issue/defect.
- Giới hạn trách nhiệm và quyền truy cập.

### 14.4. Floor walking và hypercare

Trong những ngày đầu go-live, bố trí hỗ trợ theo ca và địa điểm. Theo dõi:

- Số lượng người dùng cần trợ giúp.
- Các thao tác hay lỗi.
- Giao dịch bị dừng và thời gian xử lý.
- Vấn đề thiết bị/mạng/interface.
- Tỷ lệ ticket lặp lại.
- Nhóm chưa đạt năng lực.

Khi chuyển từ hypercare sang support thường xuyên, cần bàn giao open issue, owner, SLA, runbook và tài liệu.

## 15. Đánh giá mức sẵn sàng trước cutover

### 15.1. Readiness là đánh giá điều kiện vận hành

Không chỉ hỏi “mọi người đã sẵn sàng chưa?”. Cần kiểm tra:

- Người dùng đã biết ngày và tác động cutover chưa?
- Đã được đào tạo và thực hành trên đúng role chưa?
- Có đủ nhân sự cho từng ca và địa điểm không?
- Thiết bị, tài khoản, mạng và quyền đã hoạt động chưa?
- SOP, job aid và support contact có sẵn không?
- Các quy trình bàn giao liên phòng ban đã rõ chưa?
- Đối tác ngoài doanh nghiệp đã chuẩn bị chưa?
- Có người xử lý ngoại lệ và escalation không?

### 15.2. Readiness checklist theo nhóm

| Điều kiện | Bằng chứng |
|---|---|
| Người dùng mục tiêu được nhận diện | User/role roster theo site/shift |
| Đào tạo hoàn tất | Attendance và competency result |
| Người dùng thực hành đạt | Sandbox assessment/UAT evidence |
| Quản lý phân bổ nguồn lực | Shift roster và backup |
| Thiết bị và quyền sẵn sàng | Access/device check |
| Quy trình mới được duyệt | SOP/DoA/work instruction |
| Kênh hỗ trợ hoạt động | Support rota, contacts, escalation |
| Đối tác đã chuẩn bị | Partner confirmation/test result |
| Open issues được xử lý | Readiness issue log và quyết định |

### 15.3. Readiness rating

Có thể dùng:

- Green: điều kiện đạt, bằng chứng đầy đủ.
- Amber: còn khoảng trống có owner, hạn xử lý và workaround được duyệt.
- Red: thiếu điều kiện trọng yếu hoặc chưa có phương án kiểm soát.

Không tính trung bình màu giữa các nhóm để che một nhóm Red có thể làm gián đoạn quy trình trọng yếu. Ví dụ tất cả văn phòng đã sẵn sàng nhưng kho chính chưa có thiết bị hoặc nhân sự được đào tạo thì cutover cho quy trình xuất hàng vẫn có rủi ro lớn.

### 15.4. Readiness review và quyết định

Review theo từng địa điểm, ca, quy trình và nhóm đối tác. Sponsor/steering committee quyết định chấp nhận, hoãn hoặc triển khai theo từng phạm vi dựa trên rủi ro. Ghi rõ điều kiện, owner, thời hạn và trigger dừng.

## 16. Đo lường adoption sau go-live

### 16.1. Phân biệt output và outcome

- Output: số buổi đào tạo, số email, số người tham dự.
- Outcome: người dùng có thể hoàn thành tác vụ đúng, đúng thời gian và tuân thủ kiểm soát.
- Business result: giảm lỗi, giảm thời gian xử lý, tăng khả năng truy vết hoặc cải thiện dịch vụ.

Chỉ số output hữu ích nhưng không chứng minh thay đổi đã được áp dụng.

### 16.2. Chỉ số adoption theo nhóm

| Nhóm | Chỉ số tham khảo |
|---|---|
| AP/AR | Tỷ lệ invoice/receipt xử lý trên ERP; exception rate; thời gian xử lý |
| Kho | Tỷ lệ movement quét đúng; giao dịch ghi nhận muộn; inventory accuracy |
| Mua hàng | Tỷ lệ PO qua workflow; số PO ngoài hệ thống; approval cycle time |
| Sales | Tỷ lệ order/delivery/invoice xử lý trên ERP; credit override |
| Quản lý | Tỷ lệ approval đúng SLA; giao dịch pending; chất lượng dashboard review |
| IT/support | Ticket theo nhóm lỗi; thời gian khôi phục; incident lặp |
| Đối tác | Tỷ lệ giao dịch qua interface/portal; reject rate; thời gian phản hồi |

### 16.3. Chỉ số cần đọc cùng ngữ cảnh

Ví dụ tỷ lệ giao dịch xử lý trên ERP tăng nhưng tỷ lệ lỗi cũng tăng có thể phản ánh người dùng đang nhập nhanh nhưng chưa hiểu quy trình. Ticket giảm có thể là kết quả ổn định hoặc người dùng không biết cách yêu cầu hỗ trợ. Cần kết hợp dữ liệu hệ thống, khảo sát, phỏng vấn và quan sát.

### 16.4. Baseline và mục tiêu

Trước go-live, ghi baseline từ quy trình cũ nếu có:

- Thời gian xử lý.
- Tỷ lệ lỗi/rework.
- Tỷ lệ giao dịch ngoài hệ thống.
- Số bước/phê duyệt.
- Tỷ lệ đối soát đúng hạn.
- Mức độ hài lòng và năng lực hiện tại.

Đặt mục tiêu adoption theo nhóm và thời điểm. Không đặt một ngưỡng chung cho tất cả quy trình nếu mức độ phức tạp khác nhau.

### 16.5. Theo dõi sustainment

Sau hypercare, theo dõi:

- Người dùng mới và thay đổi vai trò.
- Release/configuration mới.
- Quy trình ngoài hệ thống quay trở lại.
- Champion chuyển việc hoặc nghỉ.
- Nhu cầu đào tạo bổ sung.
- Tác động từ thay đổi tổ chức và đối tác.

Quản trị thay đổi tiếp tục sau go-live; nó không kết thúc vào ngày hệ thống được bật.

## 17. Tích hợp quản trị thay đổi vào vòng đời triển khai ERP

### 17.1. Discovery và lựa chọn giải pháp

- Xác định nhóm chịu ảnh hưởng của vấn đề hiện tại.
- Quan sát công việc và thu thập pain points.
- Xác định stakeholder có quyền quyết định và stakeholder sử dụng hằng ngày.
- Đánh giá mức thay đổi giữa giải pháp lựa chọn và quy trình hiện tại.
- Đưa yêu cầu người dùng, khả năng tiếp cận và tác động vận hành vào tiêu chí lựa chọn.

Không chỉ hỏi lãnh đạo muốn chức năng gì; cần hiểu nhân viên và đối tác phải thay đổi công việc ra sao.

### 17.2. Fit-gap và thiết kế quy trình

- Mời process owner, key user và nhóm xử lý ngoại lệ tham gia.
- Xác nhận quy trình chuẩn và phần khác biệt theo pháp nhân/địa điểm.
- Đánh giá tác động tới role, approval, data ownership và KPI.
- Ghi nhận quyết định chuẩn hóa hoặc giữ ngoại lệ.
- Cập nhật stakeholder register khi thiết kế làm thay đổi phạm vi.

### 17.3. Build/configuration và migration

- Đánh giá tác động khi role, màn hình, workflow hoặc master data thay đổi.
- Chuẩn bị champion và nội dung truyền thông theo persona.
- Thử nghiệm tài liệu đào tạo trên cấu hình đủ ổn định.
- Xác định nhóm phải làm sạch dữ liệu và xác nhận mapping.
- Chuẩn bị người dùng tham gia data validation và reconciliation.

### 17.4. SIT và UAT

- SIT xác nhận interface và xử lý dữ liệu giữa các hệ thống.
- UAT để người dùng thực hành trên role thực tế và xác nhận quy trình.
- Ghi nhận nhóm chưa đủ kỹ năng hoặc quy trình gây khó khăn.
- Dùng kết quả UAT cập nhật impact assessment và kế hoạch đào tạo.
- Không coi việc key user tham dự UAT là bằng chứng mọi nhân viên đã sẵn sàng.

### 17.5. Cutover và go-live

- Truyền thông lịch, freeze window và công việc phải hoàn thành.
- Xác nhận user access, thiết bị, ca trực và support roster.
- Chuyển giao giao dịch đang mở và trách nhiệm xử lý.
- Bố trí floor support và escalation.
- Có trigger hoãn/dừng nếu nhóm trọng yếu chưa sẵn sàng.

### 17.6. Hypercare và tối ưu

- Theo dõi adoption, ticket và lỗi theo nhóm.
- Phân biệt lỗi sản phẩm, lỗi dữ liệu, thiếu đào tạo và chưa rõ trách nhiệm.
- Cập nhật SOP, job aid và nội dung đào tạo.
- Chuyển giao champion network sang cơ chế hỗ trợ thường xuyên.
- Đo kết quả sau go-live so với baseline.

## 18. Governance, RACI và quản lý rủi ro thay đổi

### 18.1. Governance

Quản trị thay đổi cần được gắn với governance dự án:

- Sponsor bảo trợ và truyền đạt lý do thay đổi.
- Steering committee giải quyết xung đột phạm vi/nguồn lực.
- Process owner quyết định quy trình.
- OCM lead quản lý stakeholder, impact, communication, training và readiness.
- Project manager tích hợp mốc OCM vào master plan.
- Line manager bảo đảm nhân viên có thời gian tham gia.
- Key user/champion đưa phản hồi và hỗ trợ adoption.

### 18.2. RACI tham khảo

| Hoạt động | Sponsor | Process owner | OCM lead | Line manager | Key user |
|---|---|---|---|---|---|
| Phê duyệt mục tiêu thay đổi | A | C | R | I | I |
| Stakeholder analysis | I | C | A/R | C | C |
| Change impact assessment | I | A | R | C | C |
| Communication plan | C | C | A/R | R | C |
| Training curriculum | I | A | R | C | C |
| Sắp xếp thời gian đào tạo | I | C | C | A/R | I |
| Readiness review | A | R | R | R | C |
| Adoption monitoring | I | A | R | R | C |

R = Responsible, A = Accountable, C = Consulted, I = Informed. Mỗi hoạt động chỉ nên có một A rõ ràng; điều chỉnh theo mô hình governance thực tế.

### 18.3. Change risk register

Rủi ro cần ghi:

- Nhóm chịu tác động chưa được nhận diện.
- Quản lý không phân bổ thời gian đào tạo.
- Nhân viên ca đêm không được tham gia UAT/đào tạo.
- Đối tác không kịp thay đổi interface.
- Role mới làm thay đổi quyền phê duyệt nhưng chưa truyền thông.
- Master data chưa sẵn sàng.
- Người dùng tiếp tục dùng bảng tính ngoài ERP.
- Champion nghỉ việc hoặc không đủ thời gian.
- Support model không đáp ứng khối lượng ticket.
- KPI mới bị hiểu sai hoặc tạo hành vi không mong muốn.

Mỗi rủi ro cần likelihood, impact, owner, mitigation, trigger, due date và residual risk. Rủi ro về năng lực người dùng hoặc readiness phải được đưa vào cutover decision, không chỉ lưu trong báo cáo OCM.

### 18.4. Quản lý thay đổi phạm vi

Khi dự án thêm module, site, legal entity hoặc interface:

1. Cập nhật change inventory.
2. Xác định stakeholder mới và nhóm bị tác động thêm.
3. Chấm lại impact/readiness.
4. Đánh giá nhu cầu truyền thông, đào tạo và hỗ trợ.
5. Cập nhật lịch UAT/cutover và nguồn lực.
6. Phê duyệt thay đổi kế hoạch.

Không dùng stakeholder register cũ sau khi phạm vi thay đổi mà không xác minh.

## 19. Tình huống tổng hợp: ERP cho doanh nghiệp nhiều kho và pháp nhân

### 19.1. Bối cảnh

Công ty An Phú triển khai ERP cho hai pháp nhân VN01 và SG01, một nhà máy, ba kho và bộ phận bán hàng nhiều kênh. Hệ thống mới thay các bảng tính mua hàng, phần mềm kho và công cụ kế toán rời rạc. Dự án có các luồng procure-to-pay, order-to-cash, inventory, finance và integration với WMS/đối tác vận tải.

Nhóm triển khai ban đầu xác định stakeholder gồm ban điều hành, trưởng phòng IT, kế toán trưởng và trưởng mua hàng. Sau khi quan sát công việc, dự án phát hiện các nhóm khác chịu ảnh hưởng trực tiếp:

- Nhân viên kho ca đêm dùng máy quét đời cũ.
- Nhân viên AP nhập hóa đơn từ nhiều nhà cung cấp nhỏ.
- Sales tại chi nhánh cam kết ngày giao dựa trên bảng tồn riêng.
- Nhân viên vận tải thuê ngoài gửi phiếu giao qua file.
- Data steward quản lý mã vendor và bank details.
- Nhân viên đối soát phải xử lý các giao dịch bị gửi lại.

### 19.2. Stakeholder map

| Nhóm | Power/Interest | Impact | Readiness | Rủi ro chính |
|---|---|---:|---:|---|
| CFO/Steering | Cao/Cao | 3 | 4 | Quyết định chậm, xung đột ưu tiên |
| AP/AR | Vừa/Cao | 5 | 2 | Thiếu kỹ năng, lỗi công nợ |
| Kho ca ngày | Vừa/Cao | 5 | 3 | Thay đổi thao tác và vị trí |
| Kho ca đêm | Thấp/Cao | 5 | 1 | Thiếu thiết bị, không được đào tạo |
| Sales chi nhánh | Vừa/Cao | 4 | 2 | Tiếp tục dùng bảng tồn riêng |
| Data steward | Vừa/Cao | 4 | 3 | Thay đổi master data không có owner |
| Vận tải thuê ngoài | Thấp/Cao | 3 | 2 | File/interface và cutoff |
| IT/support | Cao/Cao | 4 | 3 | Tải incident và interface |

Điểm chỉ minh họa cách đánh giá. Dự án cần xác minh qua phỏng vấn, quan sát, khảo sát và test thực hành.

### 19.3. Tác động cụ thể theo nhóm

**Kho ca đêm:** trước đây ghi nhận phiếu sau ca; hệ thống mới yêu cầu xác nhận movement bằng máy quét. Tác động rất cao về công nghệ, kỹ năng và thời điểm nhập. Hành động: kiểm tra thiết bị tại ca, pilot tại kho, đào tạo thực hành và bố trí floor support.

**AP/AR:** trước đây xử lý invoice và đối soát bằng file; hệ thống mới yêu cầu match chứng từ, xử lý exception và theo dõi workflow. Tác động rất cao về quy trình, kiểm soát và kỹ năng. Hành động: workshop theo tình huống, sandbox, đào tạo close và kiểm tra năng lực.

**Sales chi nhánh:** trước đây tự theo dõi tồn trong bảng tính; hệ thống mới dùng ATP và trạng thái tồn ERP. Tác động cao về quy trình và hành vi. Hành động: giải thích nguồn dữ liệu có thẩm quyền, đào tạo credit/availability và theo dõi giao dịch ngoài hệ thống.

**Vận tải thuê ngoài:** cần gửi phiếu giao theo schema mới và thời điểm cutoff. Tác động vừa về quy trình, cao về dữ liệu/interface. Hành động: thông báo sớm, test file, hướng dẫn lỗi và chỉ định đầu mối nội bộ.

### 19.4. Kế hoạch ưu tiên

1. Bổ sung đại diện kho ca đêm và đối tác vận tải vào stakeholder register.
2. Kiểm tra thiết bị, mạng và user access trước khi chốt lịch đào tạo.
3. Dùng key user AP/AR chạy scenario invoice/return/reconciliation.
4. Tổ chức pilot theo ca và site, có tiêu chí dừng.
5. Gửi supplier/carrier notice kèm schema và lịch test.
6. Đào tạo Sales về ATP/credit và giám sát spreadsheet ngoài hệ thống.
7. Đánh giá readiness theo site/shift thay vì lấy điểm trung bình toàn công ty.

### 19.5. Điều kiện sẵn sàng

Không đề xuất go-live cho kho ca đêm nếu thiết bị chưa tương thích, user chưa thực hành đạt hoặc không có hỗ trợ tại ca. Không coi việc trưởng kho ký xác nhận thay cho toàn bộ nhân viên là đủ. Các điều kiện còn thiếu phải có owner, due date và quyết định của sponsor.

## 20. Bài tập tự thực hành

**Tình huống:** Công ty Minh Long triển khai ERP cho trụ sở, hai chi nhánh, một nhà máy và hai kho. Dự án thay đổi quy trình mua hàng, quản lý kho, bán hàng, kế toán và báo cáo. Một số đối tác sẽ chuyển từ gửi file email sang supplier portal. Nhóm dự án hiện mới phỏng vấn ban điều hành và trưởng phòng.

Các thay đổi dự kiến:

- Kho dùng barcode và xác nhận nhập/xuất theo thời gian thực.
- AP match invoice với PO/GR và xử lý workflow.
- Buyer dùng PR/PO và approval limit.
- Sales dùng available-to-promise thay cho bảng tồn riêng.
- Finance close theo subledger/GL reconciliation.
- Nhà cung cấp gửi ASN/invoice qua portal.

**Yêu cầu:**

1. Lập danh sách stakeholder nội bộ và bên ngoài theo quy trình, địa điểm, ca và vai trò.
2. Phân nhóm power–interest và giải thích cách tham gia.
3. Chọn ít nhất sáu nhóm để đánh giá impact/readiness.
4. Xác định thay đổi theo process, role, skill, data, technology và control.
5. Tính điểm impact theo thang 1–5 với trọng số được nêu rõ.
6. Đề xuất communication/training cho AP, kho ca đêm, Sales và nhà cung cấp.
7. Xây readiness checklist theo từng site/shift.
8. Đề xuất champion network và RACI.
9. Xác định ít nhất năm rủi ro thay đổi, owner và mitigation.
10. Đưa ra điều kiện go/no-go dựa trên bằng chứng.

### 20.1. Gợi ý tự đối chiếu

- Stakeholder không chỉ gồm quản lý; phải có nhân viên thao tác, người duyệt, data owner, IT/support, ca đêm, đối tác portal và nhóm nhận đầu ra.
- Power–interest quyết định cách tham gia; impact/readiness quyết định hỗ trợ. Không bỏ nhóm power thấp nhưng impact cao.
- Kho ca đêm có thể impact cao vì thiết bị, kỹ năng và thời gian nhập thay đổi; Sales có thể impact cao vì cách cam kết tồn/giao; AP impact cao vì workflow và đối soát.
- Mỗi điểm impact cần có mô tả as-is/to-be và bằng chứng, không chấm theo cảm tính.
- Communication cho quản lý cần quyết định/nguồn lực; cho kho cần lịch, thiết bị, thao tác, hỗ trợ; cho nhà cung cấp cần schema, portal, cutoff và kênh hỗ trợ.
- Readiness phải xác minh thiết bị, user access, đào tạo thực hành, nhân sự ca, SOP, support và đối tác; không chỉ có email thông báo.
- Champion cần đại diện theo site/shift và có thời gian; RACI xác định ai chịu trách nhiệm cuối.
- Rủi ro gồm thiếu thiết bị, đối tác không sẵn sàng, người dùng quay lại bảng tính, thiếu giờ đào tạo, quyền phê duyệt sai và support quá tải.
- Go/no-go dựa trên nhóm/quy trình trọng yếu và evidence; một kho Red không thể bị che bởi điểm trung bình toàn doanh nghiệp.

## 21. Checklist nghiệm thu phân tích stakeholder và tác động

### Phạm vi và nhận diện

- [ ] Change inventory có quy trình, hệ thống, dữ liệu, quyền và địa điểm thuộc phạm vi.
- [ ] Stakeholder register bao gồm nội bộ, bên ngoài, quản lý, người dùng và nhóm hỗ trợ.
- [ ] Có đại diện theo site, shift, persona và nhóm xử lý ngoại lệ.
- [ ] Xác định process owner, data owner, decision maker và external partner owner.
- [ ] Có trạng thái as-is/to-be và các giả định còn mở.

### Đánh giá tác động và sẵn sàng

- [ ] Impact được đánh giá theo process, role, skill, data, technology, control và KPI.
- [ ] Thang điểm và trọng số được định nghĩa, có bằng chứng.
- [ ] Cờ tác động trọng yếu được xem riêng, không bị điểm trung bình che.
- [ ] Readiness được đánh giá riêng với impact.
- [ ] Heatmap có owner và hành động cho nhóm impact cao/readiness thấp.
- [ ] Stakeholder register được cập nhật khi thiết kế/phạm vi thay đổi.

### Tham gia, truyền thông và đào tạo

- [ ] Mỗi nhóm có mục tiêu tham gia và kênh phản hồi.
- [ ] Communication matrix có thông điệp, kênh, thời điểm và owner.
- [ ] Phản hồi có quyết định, action và người chịu trách nhiệm.
- [ ] Training matrix dựa trên persona và nhiệm vụ.
- [ ] Có đánh giá năng lực thực hành, không chỉ attendance.
- [ ] Champion network đại diện các địa điểm và ca làm.

### Readiness, adoption và governance

- [ ] Readiness checklist có bằng chứng thiết bị, quyền, nhân lực, SOP và support.
- [ ] Readiness được xem theo từng site/shift/quy trình trọng yếu.
- [ ] Rủi ro thay đổi có likelihood, impact, owner và mitigation.
- [ ] Có RACI rõ cho sponsor, process owner, OCM lead và line manager.
- [ ] KPI adoption có baseline, mục tiêu, owner và cách diễn giải.
- [ ] Hypercare và cơ chế sustainment có người tiếp nhận.
- [ ] Go/no-go phản ánh rủi ro thực tế và không dựa vào điểm trung bình che nhóm chưa sẵn sàng.

**Kết quả cần đạt** là dự án biết chính xác nhóm nào bị ảnh hưởng, thay đổi cụ thể là gì, mức tác động và mức sẵn sàng ra sao, ai cần tham gia quyết định, ai cần đào tạo/hỗ trợ và bằng chứng nào xác nhận họ có thể làm việc theo cách mới. Phân tích stakeholder phải được cập nhật xuyên suốt triển khai ERP và trở thành đầu vào trực tiếp cho thiết kế, UAT, cutover, hypercare và adoption.
