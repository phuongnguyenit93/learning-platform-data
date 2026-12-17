# Cơ cấu ban chỉ đạo, chủ dự án, PMO và nhóm triển khai

## 1. Vì sao triển khai ERP cần cơ cấu quản trị rõ ràng?

Triển khai ERP (Enterprise Resource Planning – hệ thống hoạch định nguồn lực doanh nghiệp) là một chương trình thay đổi cách các phòng ban vận hành và chia sẻ dữ liệu, không chỉ là dự án cài đặt phần mềm. Một quyết định về mã hàng có thể ảnh hưởng đồng thời đến mua hàng, kho, sản xuất, bán hàng và kế toán; một thay đổi quyền truy cập có thể tác động đến kiểm soát nội bộ; một lần chuyển dữ liệu thiếu đối soát có thể làm sai số dư đầu kỳ. Vì thế, nhóm kỹ thuật không thể tự quyết tất cả, nhưng cũng không thể chuyển mọi câu hỏi nhỏ lên lãnh đạo cấp cao.

**Cơ cấu quản trị dự án** trả lời năm câu hỏi:

1. **Ai chịu trách nhiệm cuối cùng** về mục tiêu kinh doanh, phạm vi, thời hạn, ngân sách và việc đưa hệ thống vào vận hành?
2. **Ai có quyền quyết định** khi các phòng ban có ưu tiên xung đột hoặc khi một thay đổi vượt ngưỡng cho phép?
3. **Ai điều phối công việc hằng ngày**, quản lý phụ thuộc, rủi ro, vấn đề và bằng chứng hoàn thành?
4. **Ai thực sự thực hiện, kiểm thử và xác nhận** quy trình, tích hợp, phân quyền, dữ liệu và chuyển đổi hệ thống?
5. **Quyết định được ghi nhận và chuyển cấp như thế nào** để không bị thất lạc, chậm trễ hoặc phê duyệt không đúng thẩm quyền?

Trong phạm vi dịch vụ **ERP_IMPLEMENTATION**, quản trị phải xuyên suốt từ lựa chọn giải pháp, khảo sát chênh lệch (fit–gap), thiết kế và cấu hình, tích hợp, phân quyền, di chuyển và đối soát dữ liệu, kiểm thử liên phòng ban đến nghiệm thu, chuyển đổi và hỗ trợ vận hành. Cơ cấu tổ chức cần được thiết lập ngay từ đầu và điều chỉnh khi dự án chuyển giai đoạn.

### Kết quả học tập

Sau bài này, người học có thể:

- Phân biệt **ban chỉ đạo**, **nhà tài trợ**, **chủ dự án**, **PMO** và **các nhóm triển khai** theo trách nhiệm và quyền phê duyệt.
- Thiết kế sơ đồ điều hành dự án ERP có sự tham gia thực chất của nghiệp vụ, CNTT, dữ liệu, kiểm soát nội bộ và đối tác triển khai.
- Áp dụng ma trận **RACI**, ma trận thẩm quyền quyết định, cơ chế họp và quy trình chuyển cấp vấn đề.
- Xác định ai ký xác nhận các mốc quan trọng: thiết kế quy trình, dữ liệu, SIT, UAT, quyết định Go/No-Go và bàn giao vận hành.
- Nhận biết dấu hiệu quản trị kém và điều chỉnh cơ cấu theo quy mô, rủi ro của dự án.

## 2. Bốn tầng trách nhiệm trong dự án ERP

Sơ đồ sau mô tả **quan hệ điều hành dự án**, không thay thế tuyến báo cáo nhân sự hay các quyền hạn pháp lý sẵn có trong doanh nghiệp.

```mermaid
flowchart TB
    S["Nhà tài trợ dự án / Sponsor"] --- SC["Ban chỉ đạo / Steering Committee"]
    SC --> PO["Chủ dự án / Project Owner"]
    PO --> PMO["PMO / Quản lý dự án"]
    PMO --> F["Trưởng nhóm nghiệp vụ và chủ quy trình"]
    PMO --> T["Trưởng nhóm CNTT, tích hợp và an toàn thông tin"]
    PMO --> D["Trưởng nhóm dữ liệu và chuyển đổi"]
    PMO --> C["Trưởng nhóm quản lý thay đổi, đào tạo, kiểm thử"]
    PMO <-. "Kế hoạch chung, phụ thuộc, vấn đề" .-> V["Quản lý dự án và chuyên gia đối tác ERP"]
    F --- U["Người dùng chủ chốt / Key Users"]
```

Có thể hiểu bốn tầng như sau:

| Tầng | Trách nhiệm trung tâm | Loại quyết định điển hình |
| --- | --- | --- |
| **Định hướng và bảo trợ** – nhà tài trợ, ban chỉ đạo | Bảo đảm dự án phục vụ mục tiêu kinh doanh; cấp nguồn lực; giải quyết xung đột chiến lược | Phê duyệt ngân sách, phạm vi trọng yếu, thay đổi mốc Go-live, mức rủi ro chấp nhận được |
| **Chịu trách nhiệm dự án** – chủ dự án | Kết nối mục tiêu kinh doanh với kết quả triển khai; điều hành và chịu trách nhiệm tổng thể trong phạm vi được giao | Ưu tiên công việc, lựa chọn phương án liên phòng ban trong thẩm quyền, đề xuất Go/No-Go |
| **Điều phối và kiểm soát** – PMO / quản lý dự án | Duy trì một kế hoạch, một nguồn dữ liệu tiến độ, một luồng xử lý quyết định và thay đổi | Điều phối nguồn lực, lịch kiểm thử, theo dõi chậm tiến độ, chuyển cấp vấn đề; không tự phê duyệt thay đổi vượt thẩm quyền |
| **Thực thi và xác nhận chuyên môn** – nhóm nghiệp vụ, CNTT, dữ liệu, kiểm thử, đối tác | Thiết kế chi tiết, cấu hình, tích hợp, làm sạch dữ liệu, kiểm thử và vận hành thử | Đề xuất giải pháp, xác nhận tiêu chí chuyên môn và chứng cứ nghiệm thu phần việc được giao |

**Nguyên tắc cốt lõi:** người có thẩm quyền kinh doanh chịu trách nhiệm về quyết định kinh doanh; người có năng lực chuyên môn chịu trách nhiệm kiểm chứng kỹ thuật và dữ liệu; PMO tổ chức để hai bên đưa ra quyết định kịp thời và có bằng chứng. Không mặc nhiên giao quyền phê duyệt kết quả kinh doanh cho nhà cung cấp ERP.

## 3. Các vai trò trọng yếu và ranh giới trách nhiệm

### 3.1. Nhà tài trợ dự án (Executive Sponsor)

Nhà tài trợ thường là một lãnh đạo đủ thẩm quyền bảo trợ mục tiêu, ngân sách và nguồn lực liên phòng ban. Trong một số doanh nghiệp, nhà tài trợ đồng thời là chủ tịch ban chỉ đạo; ở nơi khác đây là hai vai trò tách biệt.

Trách nhiệm chính gồm xác lập giá trị kinh doanh kỳ vọng, bảo vệ ưu tiên dự án trước các công việc cạnh tranh, giải quyết bất đồng giữa lãnh đạo phòng ban, bảo đảm những người có năng lực được phân bổ thời gian, và thúc đẩy quyết định khi dự án bị đình trệ. Nhà tài trợ **không cần** quản lý từng lỗi cấu hình hay từng ca kiểm thử.

**Bằng chứng thực hiện vai trò:** chấp thuận điều lệ dự án, xác nhận phân bổ nguồn lực, chủ trì hoặc tham gia quyết định quan trọng được giao, và xử lý các yêu cầu chuyển cấp có hạn xử lý rõ ràng.

### 3.2. Ban chỉ đạo (Steering Committee – SteerCo)

Ban chỉ đạo là diễn đàn ra quyết định cấp dự án, thường gồm nhà tài trợ và đại diện có thẩm quyền của tài chính, vận hành, nghiệp vụ trọng yếu, CNTT và các bộ phận kiểm soát liên quan. Đối tác triển khai thường tham dự để báo cáo hoặc tư vấn; **quyền biểu quyết và ký duyệt** phải được ghi trong điều lệ, không suy ra từ việc có mặt trong cuộc họp.

Ban chỉ đạo chịu trách nhiệm:

- Giữ dự án phù hợp với mục tiêu và lợi ích kinh doanh đã phê duyệt.
- Phê duyệt hoặc từ chối thay đổi vượt ngưỡng về phạm vi, ngân sách, nguồn lực, thời điểm hoặc mức rủi ro.
- Tháo gỡ xung đột giữa các đơn vị mà chủ dự án không thể giải quyết trong thẩm quyền.
- Quyết định các cột mốc chiến lược, đặc biệt là Go/No-Go khi đưa ERP vào vận hành chính thức.
- Chỉ đạo biện pháp khắc phục nếu dự án lệch khỏi kế hoạch cơ sở (baseline).

**Lưu ý:** ban chỉ đạo là một nhóm, nhưng hồ sơ quyết định vẫn phải nêu **người chủ trì có quyền chốt**, quy tắc biểu quyết/đồng thuận, người ký và cách xử lý khi thiếu người có thẩm quyền. Không dùng câu “ban chỉ đạo đã thống nhất” nếu chưa có biên bản và người phê duyệt xác định.

### 3.3. Chủ dự án (Project Owner)

Trong bài này, **chủ dự án** là người đại diện phía doanh nghiệp chịu trách nhiệm tổng thể về kết quả triển khai ERP theo điều lệ dự án. Tên chức danh ở từng doanh nghiệp có thể là Program Owner, Business Project Owner hoặc lãnh đạo được ủy quyền; cần ghi rõ định nghĩa vì “owner” đôi khi còn được dùng cho chủ sản phẩm hoặc chủ quy trình.

Chủ dự án:

1. Chuyển mục tiêu của ban chỉ đạo thành các kết quả, mốc kiểm soát và tiêu chí chấp nhận cụ thể.
2. Phân công **chủ quy trình**, **chủ dữ liệu** và người đại diện có quyền xác nhận của từng phòng ban.
3. Quyết định ưu tiên và tháo gỡ vướng mắc liên phòng ban trong hạn mức được ủy quyền.
4. Kiểm tra bằng chứng trước khi đề xuất nghiệm thu, Go-live hoặc đóng dự án.
5. Chịu trách nhiệm chuẩn bị tổ chức vận hành sau triển khai, bao gồm người tiếp nhận, hỗ trợ và đánh giá lợi ích.

Chủ dự án có thể giao PMO theo dõi công việc và giao trưởng nhóm giải quyết kỹ thuật, nhưng **không chuyển giao trách nhiệm giải trình tổng thể** chỉ bằng cách giao việc. Đồng thời, chữ ký tổng thể của chủ dự án không thay thế chữ ký xác nhận chuyên môn của kế toán, kho, CNTT hay bộ phận kiểm soát khi những đơn vị này chịu trách nhiệm về kết quả tương ứng.

### 3.4. PMO và quản lý dự án

**PMO (Project Management Office)** là chức năng hỗ trợ quản trị, lập kế hoạch và kiểm soát. Trong dự án nhỏ, một quản lý dự án có thể thực hiện phần lớn chức năng PMO; trong chương trình nhiều đơn vị, PMO có thể gồm người phụ trách tiến độ, tài chính dự án, rủi ro, thay đổi và chất lượng. Cần phân biệt **PMO phía doanh nghiệp** và **quản lý dự án phía đối tác**: hai bên phối hợp qua một lịch chung, nhưng chịu trách nhiệm theo tổ chức và hợp đồng của mình.

PMO duy trì các hiện vật điều hành:

| Hiện vật | Tác dụng | Cần cập nhật khi nào? |
| --- | --- | --- |
| Kế hoạch tích hợp, mốc và đường găng | Nhìn được phụ thuộc giữa thiết kế, cấu hình, tích hợp, dữ liệu, kiểm thử, đào tạo | Theo chu kỳ báo cáo và ngay khi mốc/phụ thuộc đổi |
| RAID log | Theo dõi **Risks** (rủi ro), **Assumptions** (giả định), **Issues** (vấn đề), **Dependencies** (phụ thuộc) | Khi xuất hiện hoặc đổi chủ sở hữu, mức tác động, hạn xử lý |
| Decision log | Ghi lựa chọn đã được phê duyệt, lý do, người quyết, tác động và điều kiện kèm theo | Ngay sau mỗi quyết định |
| Change log / Change Request | Đánh giá đề xuất thay đổi so với baseline và ghi thẩm quyền chấp thuận | Trước khi thực hiện thay đổi có kiểm soát |
| Ma trận trách nhiệm, lịch họp, danh sách liên hệ | Tránh lỗ hổng sở hữu công việc, người ký và luồng chuyển cấp | Khi đổi nhân sự, phạm vi hay cách phối hợp |
| Bảng theo dõi kiểm thử, lỗi, dữ liệu và điều kiện nghiệm thu | Tổng hợp bằng chứng sẵn sàng theo từng cổng chất lượng | Theo từng vòng chạy và trước cổng phê duyệt |

PMO có quyền **yêu cầu cập nhật, cảnh báo và chuyển cấp** theo quy chế đã thống nhất. PMO không được tự ý công nhận dữ liệu đã đúng, bỏ qua lỗi nghiêm trọng, phê duyệt thay đổi ngân sách hoặc tuyên bố Go-live chỉ vì kế hoạch ghi đã đến hạn.

### 3.5. Nhóm nghiệp vụ và chủ quy trình (Business / Process Owners)

Mỗi quy trình xuyên phòng ban cần có chủ sở hữu quyết định quy tắc nghiệp vụ, ví dụ: mua hàng đến thanh toán (Procure-to-Pay), đơn hàng đến thu tiền (Order-to-Cash), quản lý hàng tồn kho, sổ cái và kết chuyển. Các **key user** đại diện người sử dụng trực tiếp giúp mô tả nghiệp vụ hiện tại, phản biện thiết kế, dựng tình huống kiểm thử và đào tạo đồng nghiệp.

Trưởng nhóm nghiệp vụ/chủ quy trình phải xác nhận:

- Quy trình đích (To-Be) và các điểm thay đổi so với quy trình hiện tại (As-Is).
- Quy tắc phê duyệt, ngoại lệ, đối soát và phân tách nhiệm vụ.
- Tiêu chí chấp nhận nghiệp vụ, kịch bản UAT, các báo cáo và số liệu cần đối chiếu.
- Chất lượng dữ liệu trong phạm vi mình sở hữu và khả năng làm việc của người sử dụng sau chuyển đổi.

Khi hai phòng ban bất đồng, cần xác định **ai sở hữu kết quả end-to-end** và chuyển lên chủ dự án nếu chưa có quyết định. Ví dụ, việc thay đổi thời điểm ghi nhận hàng nhận không chỉ thuộc kho nếu ảnh hưởng tới công nợ và sổ cái.

### 3.6. Nhóm CNTT, tích hợp và an toàn thông tin

Nhóm CNTT chịu trách nhiệm chuyên môn về kiến trúc kỹ thuật, kết nối ERP với hệ thống khác, môi trường, quản lý định danh, phân quyền, giám sát, dự phòng và khả năng vận hành sau bàn giao. Người phụ trách an toàn thông tin/kiểm soát nội bộ cần được tham vấn và ký xác nhận những kiểm soát thuộc thẩm quyền của họ, đặc biệt đối với quyền nhạy cảm và **phân tách nhiệm vụ (Segregation of Duties – SoD)**.

Đối tác có thể cấu hình vai trò và phát triển tích hợp, nhưng doanh nghiệp phải xác nhận **ai được phép thực hiện giao dịch nào**, ai phê duyệt ngoại lệ và ai nhận trách nhiệm vận hành giao diện sau Go-live. Không coi kiểm thử API thành công là đủ nếu nghiệp vụ đầu cuối hoặc kiểm soát truy cập vẫn sai.

### 3.7. Nhóm dữ liệu và chuyển đổi hệ thống

Phân tách ba loại trách nhiệm để tránh nhầm lẫn:

- **Chủ dữ liệu (Data Owner, phía nghiệp vụ):** xác định ý nghĩa, quy tắc chuẩn hóa, giá trị hợp lệ và ký xác nhận chất lượng dữ liệu.
- **Người quản lý/chuyên viên dữ liệu (Data Steward / Data Lead):** làm sạch, lập ánh xạ trường, xử lý ngoại lệ, tổ chức đối soát và theo dõi lỗi.
- **Nhóm kỹ thuật / đối tác:** xây dựng quy trình trích xuất, biến đổi, nạp dữ liệu và kiểm tra kỹ thuật.

Đối soát phải bao gồm cả số lượng bản ghi, khóa liên kết, trạng thái giao dịch và **giá trị tài chính hoặc kiểm soát trọng yếu** khi có liên quan. Việc một công cụ báo “nạp thành công” không thay thế việc chủ dữ liệu chấp nhận kết quả.

### 3.8. Nhóm kiểm thử, quản lý thay đổi và hỗ trợ vận hành

Nhóm kiểm thử tổ chức **SIT (System Integration Testing – kiểm thử tích hợp hệ thống)** và **UAT (User Acceptance Testing – kiểm thử chấp nhận của người dùng)**, quản lý vòng đời lỗi và bằng chứng kết quả. Nhóm quản lý thay đổi truyền thông tác động, chuẩn bị đào tạo, hướng dẫn thao tác và hỗ trợ người dùng. Đầu mối vận hành tiếp nhận quy trình hỗ trợ, giám sát, sao lưu/phục hồi, phân tuyến sự cố và tài liệu sau chuyển đổi.

Đây có thể là các tiểu nhóm riêng hoặc những người kiêm nhiệm, nhưng **chủ sở hữu từng đầu ra phải được chỉ rõ**. UAT cần người dùng và chủ quy trình thực sự tham gia; đối tác không tự ký chấp nhận thay cho doanh nghiệp.

### 3.9. Đối tác triển khai ERP

Đối tác có thể cung cấp quản lý dự án, tư vấn quy trình, cấu hình, phát triển, chuyên gia tích hợp, di chuyển dữ liệu và hỗ trợ sau Go-live. Họ chịu trách nhiệm bàn giao đúng phạm vi hợp đồng và minh chứng chất lượng phần việc được giao.

Doanh nghiệp cần chỉ định đầu mối **quản trị hợp đồng và thay đổi phạm vi**; phân biệt yêu cầu thay đổi hợp đồng với quyết định nghiệp vụ. Khi một tùy biến có chi phí hoặc rủi ro lớn, đối tác phải trình bày phương án, tác động, dự toán và giả định; người có thẩm quyền phía doanh nghiệp mới quyết định. Điều này cũng áp dụng với đơn vị vận hành thuê ngoài và nhà cung cấp các hệ thống được tích hợp.

## 4. Thiết lập quyền quyết định trước khi dự án bắt đầu

Một sơ đồ tổ chức đẹp vẫn không có tác dụng nếu mọi quyết định đều phải chờ một người không rõ thẩm quyền. Ngay trong **Project Charter (điều lệ dự án)** cần ghi tối thiểu: mục tiêu đo lường được; phạm vi và ngoài phạm vi; baseline thời gian–chi phí–nguồn lực; thành viên và người được ủy quyền; cách ký nghiệm thu; các ngưỡng chuyển cấp; lịch báo cáo; nguyên tắc thay đổi; tiêu chí Go/No-Go; và đầu mối tiếp nhận vận hành.

### 4.1. Ma trận thẩm quyền minh họa

Các ngưỡng sau là **ví dụ thiết kế quy chế**, không phải ngưỡng bắt buộc của mọi dự án. Doanh nghiệp phải phê duyệt ngưỡng thực tế, kể cả trường hợp áp dụng quy định pháp lý, hợp đồng hoặc kiểm soát nội bộ chặt hơn.

| Tình huống | Người đề xuất / phân tích | Người quyết định | Điều kiện cần ghi nhận |
| --- | --- | --- | --- |
| Sắp xếp lại công việc trong kế hoạch, không đổi baseline và không bỏ kiểm soát | Trưởng nhóm + PMO | Chủ dự án hoặc người được ủy quyền | Kế hoạch cập nhật, các nhóm liên quan được thông báo |
| Lựa chọn cách xử lý chênh lệch quy trình trong phạm vi và tiêu chí đã duyệt | Chủ quy trình + tư vấn ERP | Chủ dự án sau xác nhận của chủ quy trình liên quan | Biên bản quyết định, ảnh hưởng đến dữ liệu/kiểm soát |
| Bổ sung module, tăng ngân sách, đổi ngày Go-live hoặc thay đổi phạm vi trọng yếu | Chủ dự án trình phương án; PMO tổng hợp tác động | Ban chỉ đạo theo quy chế | Change Request, chi phí, lịch, lợi ích, rủi ro, phương án thay thế |
| Cấp quyền nhạy cảm, ngoại lệ SoD hoặc thay đổi chuẩn bảo mật | Nghiệp vụ + CNTT + bộ phận kiểm soát | Người có thẩm quyền theo chính sách bảo mật/kiểm soát | Phê duyệt và bằng chứng kiểm soát; không bỏ qua yêu cầu bắt buộc |
| Chấp nhận dữ liệu đối soát của phòng ban | Nhóm dữ liệu lập báo cáo; nghiệp vụ kiểm tra | Chủ dữ liệu/chủ quy trình được chỉ định | Báo cáo chênh lệch, cách xử lý ngoại lệ, chữ ký xác nhận |
| Quyết định Go/No-Go đưa hệ thống vào vận hành | Chủ dự án đề xuất từ hồ sơ sẵn sàng; PMO tổng hợp | Ban chỉ đạo hoặc cá nhân được ủy quyền hợp lệ | Hồ sơ cổng chất lượng, rủi ro tồn đọng, rollback, kế hoạch hỗ trợ |

Với quyết định tập thể, phải chỉ định rõ người ký. Với điều kiện kiểm soát bắt buộc, **quyết định của ban chỉ đạo không tự động hợp thức hóa việc vi phạm chính sách hoặc quy định**; cần phương án tuân thủ và thẩm quyền phê duyệt phù hợp.

### 4.2. Phân biệt đề xuất, tham vấn và phê duyệt

Một thay đổi thường trải qua chuỗi: **phát hiện → mô tả vấn đề → xây dựng phương án → phân tích tác động → tham vấn các chủ sở hữu liên quan → quyết định theo thẩm quyền → cập nhật baseline và truyền thông → kiểm chứng thực thi**.

Ví dụ, yêu cầu tạo một trường dữ liệu khách hàng mới có thể xuất phát từ bộ phận bán hàng. Trước khi chấp thuận, nhóm cần kiểm tra liệu trường này đã có trong chuẩn ERP chưa, có ảnh hưởng CRM và dữ liệu hiện hữu không, có tạo nghĩa vụ bảo vệ dữ liệu mới không, và có thay đổi ngân sách hay mốc kiểm thử không. PMO ghi nhận và điều phối; đối tác phân tích; chủ dữ liệu và CNTT xác nhận; người có thẩm quyền ra quyết định. **“Đã trao đổi trong nhóm chat” không phải là bằng chứng phê duyệt.**

## 5. Ma trận RACI cho các công việc quan trọng

**RACI** giúp làm rõ người tham gia từng đầu việc:

- **R – Responsible:** người trực tiếp thực hiện. Một hoạt động có thể có nhiều R.
- **A – Accountable:** người chịu trách nhiệm cuối cùng và có thẩm quyền chấp thuận kết quả. Nên có **đúng một A cho mỗi hoạt động**.
- **C – Consulted:** người được hỏi ý kiến trước quyết định, trao đổi hai chiều.
- **I – Informed:** người được thông báo kết quả, thường theo một chiều.

Ma trận ví dụ dưới đây dùng sáu nhóm vai trò: **BCĐ** = ban chỉ đạo; **CDA** = chủ dự án; **PMO** = PMO/quản lý dự án phía doanh nghiệp; **NV** = chủ quy trình/chủ dữ liệu/người dùng chủ chốt theo phạm vi; **IT** = CNTT, tích hợp và bảo mật; **ĐT** = đối tác ERP. Ký hiệu **A/R** nghĩa là một vai trò vừa chịu trách nhiệm cuối cùng vừa trực tiếp làm. Đây là bản khởi đầu; khi áp dụng cần tách rõ từng cá nhân, chuyên môn và người ký thực tế.

| Hoạt động / đầu ra | BCĐ | CDA | PMO | NV | IT | ĐT |
| --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Phê duyệt phạm vi, ngân sách và mốc chính | **A** | R | C | C | C | I |
| Lập kế hoạch tích hợp và theo dõi thực hiện | I | **A** | R | C | C | R |
| Phê duyệt thiết kế quy trình To-Be liên phòng ban | I | **A** | C | R | C | R |
| Cấu hình giải pháp theo thiết kế đã duyệt | I | I | C | **A** | C | R |
| Thiết kế tích hợp và kiểm soát kỹ thuật | I | I | C | C | **A** | R |
| Phê duyệt mô hình phân quyền và kiểm soát truy cập | I | I | C | R | **A** | R |
| Làm sạch, chuyển đổi và đối soát dữ liệu | I | I | C | **A** | R | R |
| Thực hiện SIT và xử lý lỗi tích hợp | I | I | C | C | **A** | R |
| Tổ chức UAT, ghi nhận và xử lý lỗi | I | C | R | **A** | C | R |
| Phê duyệt thay đổi vượt ngưỡng baseline | **A** | R | R | C | C | C |
| Trình hồ sơ và quyết định Go/No-Go | **A** | R | R | C | C | C |
| Xác nhận hoàn tất hỗ trợ tăng cường và bàn giao vận hành | I | **A** | R | R | R | R |

Trong thực tế, dòng “phê duyệt phân quyền” có thể tách thành hai đầu ra: **chủ quy trình phê duyệt quyền nghiệp vụ** và **CNTT/kiểm soát nội bộ phê duyệt việc thực hiện đúng chính sách truy cập**. Tương tự, nghiệm thu UAT nên tách theo từng luồng nghiệp vụ thay vì gộp toàn bộ phòng ban vào một ô NV. Mục đích của RACI không phải hợp thức hóa một cơ cấu tùy ý; mục đích là khiến lỗ hổng trách nhiệm trở nên nhìn thấy được và có thể sửa.

**Kiểm tra RACI:** mỗi hàng có một A; người thực hiện có đủ năng lực và thời gian; người chịu trách nhiệm chấp thuận có quyền theo điều lệ; các điểm giao giữa phòng ban được tham vấn; đối tác không trở thành người chấp thuận cuối cùng cho kết quả kinh doanh của khách hàng.

## 6. Nhịp điều hành: họp đúng cấp, quyết định đúng hạn

Không phải cuộc họp nào cũng cần tất cả lãnh đạo. Tần suất dưới đây là **gợi ý có thể điều chỉnh** theo độ lớn và giai đoạn dự án.

| Diễn đàn | Thành phần chính | Nhịp minh họa | Đầu ra bắt buộc |
| --- | --- | --- | --- |
| Đồng bộ nhóm thực thi | Trưởng nhóm, key users, tư vấn, kỹ thuật | Hằng ngày hoặc vài lần/tuần ở giai đoạn cao điểm | Việc đã hoàn thành, trở ngại, người xử lý, hạn xử lý |
| Họp điều hành dự án | Chủ dự án, PMO doanh nghiệp, PM đối tác, trưởng nhóm | Hằng tuần | Tiến độ so baseline, RAID, thay đổi, quyết định trong thẩm quyền, nội dung chuyển cấp |
| Hội đồng thiết kế / thay đổi | Chủ quy trình liên quan, kiến trúc sư, dữ liệu, kiểm soát, PMO | Theo yêu cầu hoặc định kỳ ngắn | Phương án thiết kế, tác động, quyết định có thẩm quyền, phiên bản tài liệu |
| Ban chỉ đạo | Nhà tài trợ, thành viên BCĐ, chủ dự án; PMO báo cáo | Hai tuần hoặc hằng tháng; họp đột xuất khi cần | Quyết định về phạm vi/ngân sách/nguồn lực/rủi ro, biên bản và người ký |
| Họp cổng chất lượng | Chủ dự án và các chủ sở hữu tiêu chí nghiệm thu | Tại cuối từng giai đoạn/cổng | Chấp thuận, từ chối hoặc chấp thuận có điều kiện theo quy chế; danh sách ngoại lệ |
| Phòng điều hành cutover / hypercare | Các đầu mối nghiệp vụ, IT, dữ liệu, đối tác, hỗ trợ | Theo ca/ngày trong thời gian chuyển đổi và hỗ trợ tăng cường | Tình trạng chuyển đổi, sự cố, quyết định rollback, xác nhận vận hành |

Mỗi cuộc họp cần câu trả lời rõ cho ba việc: **điều gì đã thay đổi, ai phải quyết định, và trước hạn nào**. Biên bản ghi các lựa chọn bị loại và lý do nếu quan trọng, tránh lặp lại tranh luận khi đổi người tham gia.

### 6.1. Mẫu bản ghi quyết định

| Trường | Ví dụ minh họa |
| --- | --- |
| Mã và ngày | DEC-017, ngày quyết định được ghi trong sổ |
| Vấn đề | Quy trình nhận hàng cần xử lý sai lệch số lượng so với đơn mua |
| Các phương án | Dùng quy trình chuẩn có phê duyệt ngoại lệ; hoặc phát triển tùy biến |
| Tác động đã đánh giá | Quy trình kho, công nợ, quyền duyệt, đào tạo, chi phí và lịch kiểm thử |
| Người tham vấn | Chủ quy trình mua hàng, kho, kế toán, CNTT và đối tác |
| Người ra quyết định | Chủ dự án, trong ngưỡng đã ủy quyền |
| Quyết định và lý do | Dùng quy trình chuẩn, thiết lập quyền phê duyệt ngoại lệ; giảm thay đổi không cần thiết |
| Việc tiếp theo | Đối tác cập nhật cấu hình; kho và kế toán bổ sung ca UAT; PMO điều chỉnh kế hoạch |
| Trạng thái / bằng chứng | Đã phê duyệt; dẫn chiếu biên bản, phiên bản thiết kế, kết quả kiểm thử |

## 7. Chuyển cấp rủi ro và vấn đề: không để lỗi trôi giữa các nhóm

Một **rủi ro** là sự kiện *có thể xảy ra*; một **vấn đề (issue)** là sự kiện *đã xảy ra*; **phụ thuộc** là điều kiện do nhóm khác hoặc bên ngoài cung cấp; **giả định** là điều tạm coi đúng và cần kiểm chứng. PMO tập hợp trong RAID log, nhưng mỗi mục phải có **một owner** chịu trách nhiệm xử lý/điều phối.

Quy trình chuyển cấp gợi ý:

1. **Ghi nhận:** mô tả bằng chứng, quy trình/nhóm bị ảnh hưởng, thời điểm phát hiện và mức độ tác động; tránh dùng nhãn “khẩn cấp” khi chưa có tiêu chí.
2. **Chỉ định owner và hành động ngăn chặn:** ví dụ khóa một giao diện gây ghi sổ trùng trong môi trường kiểm thử; bảo toàn chứng cứ và xác định dữ liệu chịu ảnh hưởng.
3. **Đánh giá tính chất:** lỗi kỹ thuật, sai quy tắc nghiệp vụ, thiếu dữ liệu, xung đột nguồn lực hay yêu cầu thay đổi; xác định nhóm cần tham vấn.
4. **Giải quyết tại cấp gần công việc nhất** nếu nằm trong thẩm quyền, không làm suy giảm tiêu chí chất lượng hoặc kiểm soát bắt buộc.
5. **Chuyển lên chủ dự án**, rồi ban chỉ đạo nếu vấn đề vượt giới hạn nguồn lực, lịch, chi phí, phạm vi hoặc có rủi ro không thể chấp nhận ở cấp dưới.
6. **Theo dõi đến khi đóng:** ghi quyết định, người thực hiện, bằng chứng kiểm chứng lại và tác động tới kế hoạch/cổng chất lượng.

Ví dụ về hạn phản hồi *do dự án tự quy định*: sự cố đe dọa dữ liệu tài chính hoặc thời điểm cutover được báo ngay cho người trực có thẩm quyền; vấn đề ảnh hưởng đường găng có owner và phương án trong một ngày làm việc; đề xuất thay đổi thông thường đưa vào kỳ họp thay đổi gần nhất. Những mốc này phải được ghi trong quy chế và điều chỉnh theo tình hình vận hành, không tự coi là SLA phổ quát.

**Ví dụ chuyển cấp:** kiểm thử tích hợp phát hiện một thông điệp nhận hàng được gửi lại hai lần khiến ERP hạch toán trùng. Nhóm tích hợp chịu trách nhiệm tái hiện và sửa cơ chế chống xử lý trùng; kế toán/kho xác định tác động nghiệp vụ và cách đối soát; PMO cập nhật issue và nguy cơ chậm SIT. Nếu lỗi chưa được xử lý trước mốc đóng SIT, chủ dự án quyết định kế hoạch khắc phục và trình cấp có thẩm quyền nếu phải thay đổi ngày Go-live. Không đóng lỗi chỉ vì API đã trả mã phản hồi thành công.

## 8. Trách nhiệm theo vòng đời triển khai ERP

Tư duy quản trị cần dịch chuyển theo loại rủi ro của từng giai đoạn. Một bộ máy hoạt động tốt lúc khảo sát có thể chưa đủ khi bước vào chuyển dữ liệu và cutover.

| Giai đoạn | Đầu ra và người dẫn dắt | Cổng kiểm soát / người xác nhận |
| --- | --- | --- |
| **Khởi động và lựa chọn giải pháp** | Nhà tài trợ và chủ dự án xác lập business case, phạm vi, tiêu chí lựa chọn; nghiệp vụ và CNTT đánh giá tính phù hợp; PMO quản lý đánh giá | Ban chỉ đạo duyệt lựa chọn, ngân sách, điều lệ, chủ sở hữu và cơ chế quản trị theo thẩm quyền |
| **Khảo sát As-Is, fit–gap, thiết kế To-Be** | Chủ quy trình giải thích nhu cầu và phê duyệt luồng nghiệp vụ; đối tác đề xuất giải pháp; CNTT/kiểm soát đánh giá tác động | Chủ dự án chốt thiết kế liên phòng ban trong thẩm quyền; vấn đề đổi baseline trình ban chỉ đạo |
| **Cấu hình, tùy biến, tích hợp và phân quyền** | Đối tác xây dựng; IT xác nhận kiến trúc/tích hợp; chủ quy trình xác nhận quy tắc và vai trò; PMO theo dõi phụ thuộc | Người có thẩm quyền nghiệp vụ và kỹ thuật xác nhận thiết kế, kết quả unit test và đủ điều kiện vào SIT |
| **Chuẩn bị và chuyển dữ liệu** | Chủ dữ liệu ban hành chuẩn; nhóm dữ liệu làm sạch/ánh xạ; kỹ thuật chạy thử và lập báo cáo đối soát | Chủ dữ liệu ký các đối soát; chủ dự án kiểm tra tính sẵn sàng của toàn bộ luồng |
| **SIT và UAT liên phòng ban** | IT/đối tác thực hiện SIT; nhóm nghiệp vụ tổ chức UAT theo kịch bản đầu cuối; PMO quản lý lỗi và bằng chứng | IT xác nhận tiêu chí SIT; chủ quy trình/người được ủy quyền ký UAT; chủ dự án kiểm tra ngoại lệ tồn đọng |
| **Chuẩn bị cutover và Go/No-Go** | Chủ dự án điều hành diễn tập; PMO tập hợp tình trạng; IT, dữ liệu, nghiệp vụ, đối tác chuẩn bị phương án chuyển/khôi phục | Ban chỉ đạo hoặc người được ủy quyền ký Go/No-Go dựa trên hồ sơ sẵn sàng |
| **Go-live, hypercare, bàn giao** | Nhóm hỗ trợ vận hành theo dõi nghiệp vụ thực tế, đối soát, sửa lỗi; chủ quy trình tiếp nhận; IT nhận vận hành kỹ thuật | Chủ dự án xác nhận điều kiện kết thúc hypercare; các đơn vị nhận bàn giao theo tiêu chí, hợp đồng được áp dụng |

### 8.1. Tại sao các chữ ký ở cổng chất lượng phải khác nhau?

Một người ký “xong SIT” không có nghĩa là kế toán đã chấp nhận báo cáo công nợ. Một trưởng nhóm kỹ thuật xác nhận “di chuyển đủ số bản ghi” không có nghĩa là chủ dữ liệu đã đối soát đúng số dư. Một người dùng chủ chốt hoàn tất UAT cũng không mặc nhiên cho phép công ty chuyển đổi vào thứ Hai. Các chữ ký phản ánh **các loại rủi ro khác nhau**:

- **SIT:** hệ thống và các giao diện vận hành đúng kịch bản tích hợp, dữ liệu đi đúng luồng, lỗi nghiêm trọng được xử lý.
- **UAT:** người dùng và chủ quy trình xác nhận nghiệp vụ đầu cuối, ngoại lệ, phê duyệt, báo cáo và kiểm soát đáp ứng tiêu chí đã định.
- **Đối soát dữ liệu:** chủ dữ liệu xác nhận tính đầy đủ, chính xác và khả năng truy vết các chênh lệch.
- **Go/No-Go:** cấp có thẩm quyền chấp nhận trạng thái sẵn sàng tổng thể, cân nhắc đồng thời rủi ro nghiệp vụ, kỹ thuật, người dùng và kế hoạch dự phòng.

## 9. Tổ chức cụ thể bốn luồng có rủi ro cao

### 9.1. Tích hợp liên hệ thống

Với mỗi giao diện, cần gắn **người sở hữu nghiệp vụ ở hai đầu**, **chủ hệ thống nguồn/đích**, **người thiết kế kỹ thuật** và **người trực vận hành sau Go-live**. Hồ sơ giao diện nêu trường dữ liệu, hệ thống nguồn sự thật (system of record), tần suất, quy tắc kiểm tra, lỗi và gửi lại, chống xử lý trùng, giám sát và quy trình đối soát. Một bảng ánh xạ trường không đủ để nghiệm thu giao diện nếu thiếu trách nhiệm xử lý lỗi thực tế.

### 9.2. Phân quyền và kiểm soát nội bộ

Chủ quy trình mô tả ai cần làm nghiệp vụ; CNTT triển khai vai trò; an toàn thông tin/kiểm soát nội bộ xác nhận chính sách truy cập và SoD; chủ dự án xử lý xung đột nguồn lực hoặc quy trình; ban chỉ đạo quyết các thay đổi quản trị trong thẩm quyền. Phải thử cả **quyền được cấp** và **quyền không được phép**, gồm tài khoản dùng để tích hợp, tài khoản quản trị và trường hợp nhân sự thay đổi vị trí. Lưu danh sách ngoại lệ, thời hạn và người phê duyệt hợp lệ.

### 9.3. Di chuyển và đối soát dữ liệu

Mỗi đợt chạy thử chuyển dữ liệu cần có:

1. Bộ dữ liệu nguồn đã chốt thời điểm, phiên bản và phạm vi.
2. Quy tắc biến đổi/ánh xạ được chủ dữ liệu đồng ý.
3. Kết quả nạp: tổng bản ghi, bản ghi thành công, bị từ chối, trùng hoặc bị gộp.
4. Đối soát số lượng, khóa, số dư, tình trạng giao dịch và báo cáo trọng yếu.
5. Danh sách chênh lệch, nguyên nhân, phương án khắc phục và xác nhận lại.

**Tình huống giả định:** có 12.480 hồ sơ khách hàng đầu vào, nạp thành công 12.430 và bị từ chối 50 hồ sơ. Tỷ lệ nạp cao **không chứng minh** đủ điều kiện Go-live: phải xác định 50 hồ sơ bị loại là dữ liệu lỗi hợp lệ để loại, hồ sơ phải sửa hay khách hàng còn giao dịch cần chuyển. Riêng số dư công nợ phải trả đầu kỳ ở nguồn là **8.400.000.000 đồng**, trong ERP mới là **8.355.000.000 đồng**, chênh lệch **45.000.000 đồng**. Chủ dữ liệu/kế toán không nên ký “đã đối soát” khi chưa có bằng chứng giải thích và xử lý chênh lệch theo quy định dự án. PMO ghi nhận tình trạng và rủi ro tiến độ; đối tác không thể tự tuyên bố dữ liệu đạt chuẩn.

### 9.4. Cutover và hỗ trợ vận hành

**Cutover** là chuỗi công việc chuyển từ hệ thống cũ sang ERP mới tại một thời điểm đã kiểm soát: chốt giao dịch, trích xuất/nạp cuối, đối soát, chuyển giao diện, đổi quyền, mở hệ thống mới và giám sát. Cần có **runbook** ghi rõ thứ tự, người thực hiện, người kiểm tra, giờ dự kiến, phụ thuộc, điểm dừng, cách liên lạc và phương án khôi phục/rollback đã diễn tập trong mức khả thi.

**Hypercare** là thời gian hỗ trợ tăng cường sau Go-live. PMO và quản lý hỗ trợ không chỉ đếm ticket đã đóng mà phải kiểm tra giao dịch kinh doanh cốt lõi, số dư, báo cáo, vận hành tích hợp, thời gian xử lý lỗi, khối lượng ngoại lệ và khả năng tự xử lý của đội vận hành. Kết thúc hypercare cần quyết định bàn giao có tiêu chí, có owner vận hành, tài liệu, quyền truy cập, công cụ giám sát, danh sách tồn đọng và cam kết xử lý sau bàn giao.

## 10. Hồ sơ Go/No-Go: ban chỉ đạo cần nhìn thấy gì?

Một buổi Go/No-Go không nên chỉ trình bày phần trăm hoàn thành kế hoạch. PMO cần lập hồ sơ bằng chứng với đánh giá và chủ sở hữu tương ứng:

| Nhóm điều kiện | Bằng chứng cần kiểm tra | Chủ sở hữu xác nhận |
| --- | --- | --- |
| Quy trình và UAT | Kịch bản đầu cuối đã chạy, kết quả đạt, lỗi còn lại và ngoại lệ được chấp thuận đúng thẩm quyền | Chủ quy trình và lãnh đạo nghiệp vụ liên quan |
| Tích hợp và SIT | Kết quả SIT, cơ chế phát hiện/gửi lại lỗi, đối soát hai đầu, giám sát giao diện | Trưởng nhóm CNTT/tích hợp |
| Dữ liệu | Kết quả nạp thử và nạp cuối, chênh lệch số liệu trọng yếu, biên bản đối soát | Chủ dữ liệu / kế toán hoặc bộ phận có thẩm quyền |
| Phân quyền và kiểm soát | Ma trận vai trò, kiểm thử quyền nhạy cảm, xử lý SoD và ngoại lệ | Chủ quy trình, CNTT và bộ phận kiểm soát liên quan |
| Người dùng và hỗ trợ | Danh sách được đào tạo, hướng dẫn thao tác, đầu mối hỗ trợ, năng lực nhận sự cố | Trưởng nhóm thay đổi và đơn vị vận hành |
| Cutover và khôi phục | Runbook đã duyệt, kết quả diễn tập, cửa sổ chuyển đổi, tiêu chí dừng và rollback | Cutover lead, CNTT, chủ dự án |
| Hợp đồng và nguồn lực | Các hạng mục bàn giao bắt buộc, nhân sự trực, cam kết của đối tác, chi phí phát sinh | Chủ dự án, đầu mối hợp đồng và PMO |

Mỗi điều kiện phải có trạng thái **Đạt / Chưa đạt / Có ngoại lệ được phê duyệt**, đường dẫn bằng chứng, người xác nhận và thời điểm cập nhật. Các tiêu chí **bắt buộc** như tính đúng đắn của số dư trọng yếu hoặc kiểm soát truy cập không được chuyển thành “đạt” chỉ bằng cách đổi màu báo cáo.

Ban chỉ đạo nhận tối thiểu ba phương án khi có rủi ro đáng kể: **Go** theo kế hoạch kèm biện pháp kiểm soát; **Go có điều kiện** chỉ khi các điều kiện và quyền phê duyệt cho phép; hoặc **No-Go** kèm lịch sửa, thử lại và dự kiến ra quyết định tiếp. Mỗi lựa chọn cần nêu rõ tác động và người chịu trách nhiệm, tránh tạo sức ép “đã công bố lịch nên buộc phải Go”.

## 11. Tình huống tổng hợp: mâu thuẫn về dữ liệu trước ngày chuyển đổi

**Bối cảnh giả định:** doanh nghiệp triển khai các phân hệ mua hàng, kho và tài chính trên một ERP mới. Ban chỉ đạo đã phê duyệt thời điểm Go-live. PMO báo cáo UAT nghiệp vụ đã hoàn tất phần lớn, nhưng trong lần diễn tập chuyển dữ liệu cuối, nhóm kế toán phát hiện **45 triệu đồng chênh lệch công nợ** so với sổ nguồn và nhóm kho còn tranh luận cách xử lý hàng đang đi đường. Đối tác khẳng định quy trình nạp dữ liệu hoạt động đúng kỹ thuật và đề nghị giữ lịch.

### Xử lý theo đúng cơ cấu trách nhiệm

**Bước 1 – Ghi nhận và bảo toàn chứng cứ.** Nhóm dữ liệu lưu bản nguồn/đích, phiên bản ánh xạ và báo cáo chênh lệch. PMO tạo issue với mức độ ảnh hưởng và hạn xử lý gắn với mốc Go/No-Go. Không dùng nhận định “chỉ lệch ít” thay cho tiêu chí đối soát.

**Bước 2 – Phân công giải quyết đúng chủ sở hữu.** Kế toán với tư cách chủ dữ liệu làm rõ nguyên nhân 45 triệu đồng; nhóm kỹ thuật và đối tác truy vết biến đổi/nạp; chủ quy trình kho và mua hàng thống nhất quy tắc hàng đang đi đường và tác động đến nhận hàng/công nợ. CNTT kiểm tra tác động đến giao diện nguồn.

**Bước 3 – Đưa ra phương án có bằng chứng.** Có thể sửa dữ liệu nguồn, sửa mapping, xử lý nghiệp vụ ngoại lệ có kiểm soát hoặc lùi lần nạp cuối; mỗi phương án cần thời gian thử lại, kết quả đối soát mới và tác động tới lịch, quyền kiểm soát, người dùng.

**Bước 4 – Quyết định theo thẩm quyền.** Chủ dự án phối hợp PMO tổng hợp hồ sơ. Nếu lỗi ảnh hưởng tiêu chí bắt buộc hoặc làm thay đổi mốc được ban chỉ đạo phê duyệt, phải trình Go/No-Go ở cấp có thẩm quyền. Đối tác tư vấn khả năng kỹ thuật; **không thay chủ dữ liệu ký số liệu** và **không thay ban chỉ đạo quyết định rủi ro tổng thể**.

**Bước 5 – Xác minh đóng vấn đề.** Chỉ đóng khi đối soát mới được xác nhận, kịch bản UAT/SIT liên quan được chạy lại nếu cần, kế hoạch cutover cập nhật và biên bản quyết định lưu được truy vết.

Điểm học tập: phân chia trách nhiệm hiệu quả giúp quyết định nhanh **vì đã biết đúng người cần quyết**, đồng thời giữ được các điểm kiểm soát cần thiết.

## 12. Bộ tài liệu quản trị tối thiểu và chỉ số theo dõi

Ngay cả dự án quy mô vừa cũng nên duy trì một bộ tài liệu thống nhất, có nơi lưu trữ và lịch sử phiên bản:

| Tài liệu | Trường tối thiểu để sử dụng được |
| --- | --- |
| **Project Charter** | Mục tiêu, phạm vi/ngoài phạm vi, ngân sách, mốc, sponsor/owner, quyền quyết định, tiêu chí thành công |
| **Sơ đồ tổ chức + danh bạ vai trò** | Tên người thay vì chỉ tên phòng ban, người thay thế, phạm vi ký duyệt, đầu mối đối tác |
| **RACI và ma trận thẩm quyền** | Hoạt động, một A, các R/C/I, ngưỡng chuyển cấp, người quyết khi bất đồng |
| **Integrated Plan / Milestone Plan** | Kết quả cần bàn giao, phụ thuộc, owner, ngày baseline, ngày dự báo, trạng thái |
| **RAID + Decision + Change Logs** | ID, mô tả, tác động, độ ưu tiên, owner, hạn, phương án, người phê duyệt, bằng chứng đóng |
| **Danh sách tiêu chí nghiệm thu** | Tiêu chí, cách kiểm tra, kết quả, người xác nhận, lỗi/ngoại lệ, liên kết bằng chứng |
| **Cutover Runbook + Hypercare Plan** | Trình tự, người thực hiện/kiểm tra, điểm dừng, phục hồi, liên hệ, trực hỗ trợ, điều kiện bàn giao |

### Chỉ số theo dõi có ý nghĩa

- **Sức khỏe kế hoạch:** số mốc trên đường găng trễ so baseline, số phụ thuộc chưa giải quyết trước hạn, mức tiêu thụ nguồn lực và ngân sách theo dự báo.
- **Khả năng ra quyết định:** số quyết định quá hạn, thời gian xử lý vấn đề theo mức độ, số yêu cầu thay đổi chưa được phê duyệt nhưng đã có tác động.
- **Chất lượng nghiệp vụ và kỹ thuật:** tỷ lệ kịch bản SIT/UAT đạt theo mức độ quan trọng, lỗi nghiêm trọng còn mở, kết quả kiểm thử hồi quy.
- **Chất lượng dữ liệu:** độ đầy đủ và tính đúng đắn theo các chỉ số đã thỏa thuận, số chênh lệch chưa giải thích, chủ dữ liệu chưa ký xác nhận.
- **Mức sẵn sàng vận hành:** người dùng đã được đào tạo theo vai trò, khả năng xử lý giao dịch đầu cuối, đầu mối hỗ trợ và tài liệu vận hành đã nhận bàn giao.

Không đánh giá dự án chỉ bằng “% task hoàn thành”: một hạng mục nhỏ về đối soát công nợ hay phân quyền có thể quyết định toàn bộ khả năng Go-live. Trạng thái **xanh / vàng / đỏ** cần có định nghĩa bằng ngưỡng và bằng chứng; PMO công bố quy tắc trước khi áp dụng, không đổi định nghĩa để làm đẹp báo cáo.

## 13. Sai lầm thường gặp và cách khắc phục

| Dấu hiệu | Hệ quả | Cách sửa ở cấp quản trị |
| --- | --- | --- |
| Ban chỉ đạo có tên nhưng không dự họp hoặc không quyết định | Các vấn đề vượt thẩm quyền bị treo, dự án trượt lịch | Bổ nhiệm người ký/ủy quyền, lịch quyết định, ngưỡng triệu tập đột xuất |
| Chủ dự án chỉ là người nhận báo cáo, không điều phối được phòng ban | Không ai sở hữu đầu ra liên phòng ban | Làm rõ quyền điều phối nguồn lực, người chịu trách nhiệm cuối cùng và tuyến chuyển cấp |
| PMO tự ký nghiệm thu nghiệp vụ hoặc dữ liệu | Chất lượng không được người sở hữu kiểm chứng | Trả quyền ký cho chủ quy trình/chủ dữ liệu, PMO giữ vai trò quản lý bằng chứng |
| Mọi thay đổi nhỏ đều đưa lên ban chỉ đạo | Ra quyết định chậm, lãnh đạo quá tải | Phê duyệt ma trận thẩm quyền và ngưỡng thay đổi |
| Đối tác vừa thiết kế vừa tự tuyên bố UAT đạt | Thiếu kiểm tra độc lập của doanh nghiệp | Giao chủ quy trình/ký duyệt UAT; đối tác cung cấp bản sửa và chứng cứ |
| Một key user phải tham gia dự án nhưng không được cấp thời gian | Thiết kế, dữ liệu, UAT trễ và chất lượng kém | Sponsor phân bổ năng lực thực tế và người thay thế, PMO theo dõi tải |
| Chỉ quan tâm cấu hình, bỏ qua dữ liệu, phân quyền, đào tạo | Go-live gặp sai số, truy cập sai, người dùng không sẵn sàng | Có chủ sở hữu và cổng chất lượng riêng cho từng luồng |
| Dự án “đóng” khi phần mềm mở cho người dùng | Không có ai nhận sự cố và tồn đọng | Quy định hypercare, tiêu chí thoát, owner vận hành và bàn giao có ký nhận |

### Điều chỉnh theo quy mô dự án

Với dự án nhỏ, có thể kiêm nhiệm sponsor/chủ tịch ban chỉ đạo hoặc PMO/quản lý dự án, và tổ chức ban chỉ đạo gọn. Tuy nhiên **không được bỏ trống trách nhiệm**: vẫn cần người quyết về ngân sách/phạm vi, người điều hành, chủ quy trình ký UAT, chủ dữ liệu ký đối soát và người chịu trách nhiệm CNTT. Với chương trình nhiều công ty, quốc gia hoặc nhiều đợt triển khai, có thể bổ sung hội đồng kiến trúc, nhóm quản trị dữ liệu, đầu mối tuân thủ và PMO cấp chương trình, nhưng phải làm rõ ranh giới giữa quyền quyết định toàn chương trình và quyền quyết định tại từng đơn vị.

## 14. Thực hành tự kiểm tra

**Bài tập:** Một dự án ERP có ba đơn vị chính: tài chính, mua hàng và kho. Sau khi hoàn tất thiết kế, kho đề nghị thêm bước duyệt phiếu nhập; tài chính cho rằng bước đó làm chậm ghi nhận công nợ; đối tác nói có thể tùy biến trong ba tuần, vượt thời gian dự phòng của dự án. Trong khi đó, PMO chưa có RACI được ký duyệt.

Hãy tự trả lời:

1. Những vai trò nào cần tham vấn để đánh giá yêu cầu, và ai được quyền chốt khi thay đổi làm chậm mốc đã phê duyệt?
2. Ai mô tả quy tắc nghiệp vụ, ai lượng hóa ảnh hưởng kỹ thuật, ai cập nhật kế hoạch và hồ sơ thay đổi?
3. Những bằng chứng nào phải có trước khi đưa đề xuất lên ban chỉ đạo?
4. Nếu thay đổi được phê duyệt, ai chịu trách nhiệm cập nhật UAT, phân quyền và đào tạo?

**Gợi ý tự đối chiếu:** chủ quy trình kho, mua hàng và tài chính phải thống nhất tác động nghiệp vụ; CNTT/kiểm soát đánh giá phân quyền; đối tác đánh giá khả thi, chi phí, tác động kiến trúc; PMO quản lý Change Request và baseline; chủ dự án đề xuất phương án; ban chỉ đạo hoặc người được ủy quyền chốt khi vượt ngưỡng. Hồ sơ cần phương án dùng cấu hình chuẩn so với tùy biến, chi phí, lịch, rủi ro, kiểm soát và ca kiểm thử. Sau phê duyệt, từng trưởng nhóm cập nhật đầu ra thuộc mình; PMO kiểm tra sự đồng bộ, còn chủ dự án chịu trách nhiệm tổng thể.

## 15. Danh sách kiểm tra khi thiết lập bộ máy dự án

Trước buổi khởi động chính thức, có thể dùng danh sách sau để rà soát:

- [ ] Nhà tài trợ, ban chỉ đạo, người chủ trì/ký quyết định và người thay thế đã được xác định bằng tên.
- [ ] Chủ dự án có quyền hạn, mục tiêu, nguồn lực và ranh giới ủy quyền rõ ràng.
- [ ] PMO phía doanh nghiệp và quản lý dự án đối tác có một cơ chế lập kế hoạch, báo cáo và chuyển cấp thống nhất.
- [ ] Mỗi quy trình end-to-end, tập dữ liệu trọng yếu, giao diện, nhóm quyền và hạng mục kiểm thử đều có owner.
- [ ] RACI có đúng một A cho mỗi đầu ra; người được giao đã hiểu và xác nhận trách nhiệm.
- [ ] Ma trận thẩm quyền quy định rõ quyết định thường ngày, thay đổi baseline, ngoại lệ kiểm soát và Go/No-Go.
- [ ] Có lịch họp, quy tắc biên bản, RAID log, decision log và quản lý thay đổi có truy vết.
- [ ] Tiêu chí SIT, UAT, đối soát dữ liệu, cutover, rollback, hypercare và nghiệm thu có người ký phù hợp.
- [ ] Các key user và chủ dữ liệu được phân bổ thời gian thực tế để thiết kế, kiểm thử, đối soát và đào tạo.
- [ ] Đội vận hành đã được tham gia trước Go-live và có điều kiện nhận bàn giao cụ thể.

**Nguyên tắc ghi nhớ:** ban chỉ đạo **định hướng và quyết các vấn đề vượt thẩm quyền**; chủ dự án **chịu trách nhiệm tổng thể về kết quả**; PMO **làm cho kế hoạch, rủi ro và quyết định được điều phối, truy vết**; nhóm triển khai **tạo và kiểm chứng đầu ra trong chuyên môn của mình**. Với ERP, chất lượng quản trị được thể hiện rõ nhất ở thời điểm nhiều phòng ban phải cùng xác nhận một quyết định khó: dữ liệu có đúng chưa, quy trình có vận hành được chưa, ai chấp nhận rủi ro và ai sẽ tiếp nhận hệ thống ngày mai.
