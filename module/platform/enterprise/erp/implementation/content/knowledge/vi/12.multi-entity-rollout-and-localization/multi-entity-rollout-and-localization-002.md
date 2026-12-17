# Phân định quyết định thuộc tập đoàn, pháp nhân và nhóm vận hành tại địa phương

## 1. Mục tiêu: thống nhất cách vận hành mà vẫn giữ đúng trách nhiệm từng đơn vị

Trong dự án **ERP_IMPLEMENTATION** có nhiều công ty thành viên, chi nhánh và địa điểm vận hành, một quyết định thiết kế có thể ảnh hưởng đồng thời đến báo cáo hợp nhất, sổ kế toán pháp định, thuế, mua hàng, kho, bán hàng, dữ liệu và quyền truy cập. Nếu mọi quyết định đều do tập đoàn áp đặt, quy trình địa phương có thể không đáp ứng nghĩa vụ pháp lý hoặc thực tế vận hành. Nếu mỗi pháp nhân tự chọn cách làm, dữ liệu và kiểm soát dễ phân mảnh, khó hợp nhất và tốn chi phí duy trì.

Vì vậy, dự án cần xác định rõ **ai có quyền quyết định điều gì, ai phải được tham vấn, ai thực hiện và ai chịu trách nhiệm kiểm tra**. Ba cấp thường cần phân biệt:

- **Tập đoàn (Group):** đặt chính sách và chuẩn chung, kiến trúc tổng thể, dữ liệu dùng chung, nguyên tắc kiểm soát và mục tiêu quản trị.
- **Pháp nhân (Legal Entity):** chịu trách nhiệm pháp lý và kế toán của từng công ty; xác nhận yêu cầu địa phương về thuế, báo cáo, ngân hàng, hợp đồng, ủy quyền và nghĩa vụ lưu trữ.
- **Nhóm vận hành tại địa phương (Local Operations):** tổ chức công việc tại chi nhánh, kho, cửa hàng hoặc đơn vị dịch vụ theo chính sách và giới hạn được giao.

Ba cấp này không phải ba phòng ban cố định. Một tập đoàn có thể có nhiều pháp nhân trong cùng quốc gia; một pháp nhân có thể vận hành nhiều kho ở nhiều tỉnh; một nhóm dịch vụ dùng chung có thể xử lý giao dịch cho nhiều pháp nhân. **Quốc gia, pháp nhân, đơn vị vận hành và trung tâm dịch vụ dùng chung là các chiều tổ chức khác nhau**, không được đồng nhất khi thiết kế ERP.

Sau bài học, người học có thể:

1. Phân loại quyết định theo cấp tập đoàn, pháp nhân và vận hành địa phương dựa trên tác động, thẩm quyền và nghĩa vụ liên quan.
2. Xác định phần nào của quy trình phải dùng chuẩn chung, phần nào được phép cấu hình tại pháp nhân hoặc địa điểm.
3. Xây dựng ma trận quyền quyết định, trách nhiệm tham vấn và cấp phê duyệt có thể kiểm tra.
4. Thiết kế cơ chế xử lý ngoại lệ địa phương, yêu cầu bản địa hóa, dữ liệu, phân quyền và thay đổi sau khi triển khai nhiều đơn vị.
5. Bàn giao quyết định thành cấu hình ERP, test case, kế hoạch triển khai theo đợt và cơ chế vận hành sau go-live.

## 2. Phân biệt ba cấp tổ chức trước khi phân quyền quyết định

| Cấp | Bản chất | Ví dụ | Trách nhiệm điển hình |
|---|---|---|---|
| **Tập đoàn** | Cấp quản trị nhiều pháp nhân, đặt mục tiêu và chính sách chung. | Hội sở, ban điều hành tập đoàn, trung tâm quản trị dữ liệu. | Mô hình hoạt động chung, chính sách tài chính tập đoàn, kiến trúc ERP, chuẩn dữ liệu, hợp nhất và kiểm soát cấp tập đoàn. |
| **Pháp nhân** | Một tổ chức pháp lý có trách nhiệm riêng theo hồ sơ và thẩm quyền áp dụng. | Công ty TNHH A, công ty cổ phần B, công ty con tại quốc gia khác. | Sổ sách pháp định, nghĩa vụ thuế, hợp đồng, tài khoản ngân hàng, người đại diện và phê duyệt theo thẩm quyền của pháp nhân. |
| **Đơn vị vận hành địa phương** | Đơn vị thực hiện công việc ở một địa điểm hoặc phạm vi nghiệp vụ được giao. | Kho K01, cửa hàng C02, chi nhánh bán hàng, đội giao nhận. | Ca làm, phân công người dùng, vị trí lưu hàng, lịch nhận hàng, kiểm kê và xử lý tác vụ hằng ngày trong giới hạn được duyệt. |

### 2.1. Pháp nhân không đồng nghĩa với địa điểm

Một pháp nhân có thể có nhiều kho và cửa hàng; các kho đó không tự động là pháp nhân riêng. Ngược lại, hai công ty cùng đặt văn phòng trong một tòa nhà vẫn có thể có sổ kế toán, tài khoản ngân hàng, nghĩa vụ thuế và hợp đồng riêng. Thiết kế ERP cần mô hình hóa đúng:

- **Pháp nhân/công ty:** ranh giới sổ kế toán, quyền pháp lý, báo cáo và giao dịch nội bộ.
- **Chi nhánh/đơn vị kinh doanh:** cách tổ chức hoặc báo cáo theo cơ cấu doanh nghiệp; ý nghĩa pháp lý cần được xác minh theo từng trường hợp.
- **Kho/địa điểm:** nơi lưu, nhận, xuất, chuyển và kiểm kê hàng.
- **Bộ phận/trung tâm chi phí:** chiều trách nhiệm và phân tích quản trị, có thể dùng chung giữa nhiều địa điểm.
- **Trung tâm dịch vụ dùng chung (Shared Services):** nhóm thực hiện tác vụ cho nhiều pháp nhân theo ủy quyền; việc thao tác thay pháp nhân không làm mất trách nhiệm phê duyệt của người có thẩm quyền pháp nhân.

Trước khi chọn cấu trúc company, business unit, warehouse hoặc cost center trong ERP, nhóm kiến trúc phải làm rõ **ranh giới pháp lý và luồng nghiệp vụ thực tế**. Không tạo một company cho mỗi kho chỉ vì cần báo cáo tồn riêng; cũng không gộp nhiều pháp nhân vào một sổ chỉ vì cùng dùng thương hiệu.

### 2.2. Quyền quyết định khác với quyền thực hiện

Một nhân viên trung tâm dịch vụ có thể nhập hóa đơn cho ba pháp nhân, nhưng không nhất thiết có quyền phê duyệt thanh toán của cả ba. Một trưởng kho có thể điều chỉnh vị trí hàng theo quy trình, nhưng không được tự thay chính sách giá vốn hoặc kỳ kế toán. Một tập đoàn có thể ban hành chuẩn mã nhà cung cấp, nhưng pháp nhân vẫn chịu trách nhiệm xác minh hồ sơ và chấp thuận quan hệ giao dịch theo thẩm quyền.

Trong mỗi quyết định cần phân biệt:

1. **Quyền đặt chính sách/chuẩn:** ai định nghĩa nguyên tắc chung?
2. **Quyền phê duyệt ngoại lệ:** ai chấp nhận sai khác so với chuẩn và trong giới hạn nào?
3. **Quyền cấu hình:** ai được thay đổi thiết lập trên ERP sau khi quyết định được duyệt?
4. **Quyền thực hiện nghiệp vụ:** ai tạo, xác nhận, ghi nhận hoặc xử lý giao dịch?
5. **Quyền giám sát và kiểm tra:** ai theo dõi tuân thủ, đối soát và xử lý vi phạm?

Nếu chỉ ghi tên một cấp là “owner” mà không phân biệt năm loại quyền này, ma trận trách nhiệm sẽ không đủ để thiết kế phân quyền và kiểm soát nội bộ.

## 3. Nguyên tắc phân định quyền quyết định

### 3.1. Dùng chuẩn chung cho điều cần nhất quán toàn tập đoàn

Tập đoàn thường có lợi thế khi thống nhất các nội dung ảnh hưởng nhiều pháp nhân:

- Kiến trúc ERP, nguyên tắc tích hợp, môi trường, an toàn thông tin và quản lý phiên bản.
- Khung dữ liệu chủ, quy tắc định danh, từ điển dữ liệu và nguyên tắc chất lượng.
- Mô hình tài khoản quản trị tập đoàn, chuẩn phân nhiệm và quy tắc kiểm soát tối thiểu.
- Cấu trúc báo cáo quản trị, KPI, chiều phân tích và nguyên tắc hợp nhất.
- Chính sách mua sắm, phê duyệt, hạn mức và nguyên tắc giao dịch nội bộ trong phạm vi thẩm quyền.
- Quy trình lõi cần vận hành nhất quán, ví dụ tạo nhà cung cấp, kiểm soát đơn mua, đối chiếu chứng từ và đóng kỳ.

Chuẩn chung giúp giảm biến thể, đơn giản hóa đào tạo, tích hợp, bảo trì và so sánh hiệu quả giữa các đơn vị. Tuy nhiên, chuẩn tập đoàn phải ghi rõ **phạm vi áp dụng, người có thẩm quyền, phiên bản và cơ chế ngoại lệ**.

### 3.2. Giao quyền cho pháp nhân khi quyết định gắn với trách nhiệm pháp lý hoặc sổ sách riêng

Pháp nhân cần tham gia và thường phải phê duyệt các quyết định liên quan:

- Chế độ sổ sách, hệ thống tài khoản pháp định, kỳ kế toán và báo cáo phải lập theo nghĩa vụ áp dụng.
- Cấu hình thuế, hóa đơn, chứng từ, định dạng báo cáo và lịch nộp theo yêu cầu tại nơi pháp nhân hoạt động.
- Tài khoản ngân hàng, người ký, phương thức thanh toán và quyền phê duyệt tài chính.
- Hợp đồng, thông tin pháp lý, địa chỉ, mã định danh và hồ sơ đối tác thuộc pháp nhân.
- Quy tắc lưu giữ hồ sơ, truy cập dữ liệu và chuyển dữ liệu qua biên giới khi có ràng buộc.
- Các ngoại lệ địa phương có tác động đến rủi ro, báo cáo hợp nhất hoặc chính sách tập đoàn.

Tập đoàn có thể đặt **chuẩn quản trị tối thiểu** và yêu cầu dữ liệu có thể quy đổi/hợp nhất, nhưng không được dùng chuẩn quản trị nội bộ để bỏ qua nghĩa vụ pháp lý hoặc thẩm quyền của pháp nhân. Khi có xung đột, cần đưa vấn đề tới bộ phận pháp chế/thuế/kế toán có chuyên môn và người có thẩm quyền; không tự suy đoán rằng một quy trình chung phù hợp mọi quốc gia.

### 3.3. Giao quyền vận hành cho địa phương trong giới hạn đã phê duyệt

Nhóm địa phương thường được quyền quyết định cách tổ chức thực hiện hằng ngày:

- Phân công ca và người dùng trong phạm vi vai trò đã cấp.
- Lịch nhận hàng, lịch kiểm kê, vị trí lưu trữ và phân luồng giao nhận.
- Bố trí công việc, xử lý sự cố vận hành và ưu tiên tác vụ trong SLA.
- Một số tham số vận hành có giới hạn như mức cảnh báo tồn, lịch bổ sung hàng hoặc ngưỡng tác vụ được giao quyền.
- Ngôn ngữ hướng dẫn, định dạng hiển thị, nhãn kho và cách tổ chức hỗ trợ người dùng.

Địa phương **không tự ý** thay đổi tài khoản kế toán, quyền truy cập dữ liệu pháp nhân khác, thuế, hạn mức phê duyệt, chính sách giá vốn hoặc giao diện tích hợp chung nếu chưa có thẩm quyền. Tham số được giao quyền cần có khoảng giá trị, người phê duyệt, nhật ký và khả năng hoàn nguyên.

### 3.4. Ưu tiên nghĩa vụ pháp lý và bảo vệ kiểm soát

Khi một yêu cầu địa phương có vẻ xung đột với chuẩn tập đoàn:

1. Xác định yêu cầu đó có phải nghĩa vụ pháp lý/quy định bắt buộc hay chỉ là thói quen hoặc mong muốn vận hành.
2. Yêu cầu người có chuyên môn xác minh nguồn và phạm vi áp dụng.
3. Xác định mức khác biệt tối thiểu cần thiết để đáp ứng yêu cầu.
4. Đánh giá tác động đến dữ liệu, kiểm soát, hợp nhất, tích hợp, chi phí và bảo trì.
5. Xin phê duyệt ngoại lệ đúng thẩm quyền, có ngày hiệu lực và ngày xem xét lại.

Không nên coi mọi khác biệt địa phương là ngoại lệ pháp lý. Ngược lại, không được bác bỏ một yêu cầu pháp lý chỉ vì làm tăng số biến thể cấu hình.

## 4. Mô hình cấp quyền quyết định bốn mức

Một mô hình thực dụng có thể dùng bốn mức dưới đây. Tên gọi là quy ước quản trị của dự án, không phải cấp tổ chức bắt buộc.

| Mức | Ý nghĩa | Ai quyết định? | Ví dụ |
|---|---|---|---|
| **G0 – Chuẩn tập đoàn bắt buộc** | Một quy tắc dùng chung, không được thay đổi tại pháp nhân hoặc địa phương nếu chưa qua quy trình ngoại lệ. | Chủ chính sách cấp tập đoàn hoặc hội đồng thiết kế được ủy quyền. | Mã định danh dùng chung, chuẩn bảo mật, nguyên tắc phân nhiệm, định dạng báo cáo hợp nhất. |
| **G1 – Tập đoàn sở hữu, pháp nhân tham gia** | Tập đoàn định hướng/ban hành; pháp nhân cung cấp yêu cầu, kiểm tra và phê duyệt phần nghĩa vụ thuộc mình. | Process owner/Design Authority tập đoàn sau khi có ý kiến và sign-off chuyên môn pháp nhân. | Quy trình mua chung, khung tài khoản quản trị, quy tắc giao dịch nội bộ. |
| **E – Pháp nhân quyết định trong khung** | Quyết định riêng cho sổ, nghĩa vụ hoặc hoạt động của pháp nhân, vẫn tuân chuẩn chung. | Người đại diện/chủ quy trình/người duyệt được ủy quyền của pháp nhân. | Cấu hình thuế, tài khoản pháp định, ngân hàng và lịch báo cáo theo yêu cầu được xác minh. |
| **L – Địa phương thực hiện trong giới hạn** | Tham số hoặc cách tổ chức tác nghiệp được giao quyền. | Quản lý đơn vị, kho hoặc trưởng nhóm vận hành. | Lịch kiểm kê, phân ca, vị trí lưu trữ, điều phối nhận hàng. |

**Ngoại lệ** là một luồng phê duyệt riêng, không phải mức thứ năm cho phép tùy ý thay chuẩn. Một đề xuất vượt G0 phải được phân tích, phê duyệt bởi đúng chủ sở hữu chính sách và lưu ngày hết hạn hoặc điều kiện xem xét lại.

### 4.1. Cây câu hỏi để phân loại quyết định

Khi nhận một yêu cầu thay đổi, hỏi lần lượt:

1. Quyết định có ảnh hưởng đến **nhiều pháp nhân**, báo cáo hợp nhất, kiến trúc hoặc chuẩn dữ liệu không? Nếu có, cần chủ sở hữu cấp tập đoàn.
2. Nó có liên quan đến **sổ pháp định, thuế, hợp đồng, ngân hàng hoặc nghĩa vụ riêng của một pháp nhân** không? Nếu có, phải có xác nhận/phê duyệt pháp nhân và chuyên môn liên quan.
3. Nó chỉ ảnh hưởng cách thực hiện tác vụ tại một địa điểm, trong một giới hạn đã được duyệt không? Nếu có, có thể giao cấp vận hành địa phương.
4. Nó có làm suy yếu kiểm soát, phân nhiệm, bảo mật, tính toàn vẹn hoặc khả năng hợp nhất không? Nếu có, không giao quyền tự quyết ở cấp thấp hơn.
5. Có phải yêu cầu bắt buộc từ pháp luật/quy định hay chỉ là sở thích? Nếu chưa rõ, giữ trạng thái chờ xác minh.

Một quyết định có thể cần **nhiều chữ ký ở các chiều khác nhau**: tập đoàn phê duyệt chuẩn, pháp nhân xác nhận tuân thủ, địa phương xác nhận khả năng vận hành. Điều đó không có nghĩa ba cấp cùng có quyền phủ quyết mọi tham số; ma trận phải nói rõ ai accountable cho từng quyết định.

## 5. Ma trận quyền quyết định theo lĩnh vực ERP

Bảng sau là mẫu định hướng. Doanh nghiệp phải điều chỉnh theo cơ cấu, pháp luật áp dụng và phân quyền nội bộ.

| Lĩnh vực | Tập đoàn | Pháp nhân | Địa phương/vận hành |
|---|---|---|---|
| **Kiến trúc ERP** | Chọn kiến trúc tổng thể, nguyên tắc tenant/company, tích hợp, bảo mật và chuẩn phát hành. | Xác nhận ranh giới dữ liệu, yêu cầu báo cáo và điều kiện vận hành của pháp nhân. | Nêu nhu cầu thiết bị, kết nối và lịch hoạt động tại địa điểm. |
| **Quy trình mua hàng** | Ban hành quy trình chuẩn, nguyên tắc phê duyệt và kiểm soát nhà cung cấp. | Xác nhận người có thẩm quyền, hợp đồng và nghĩa vụ riêng. | Lập yêu cầu, nhận hàng, kiểm đếm và xử lý ngoại lệ theo quyền. |
| **Tài chính và tài khoản** | Định nghĩa cấu trúc báo cáo quản trị, mapping hợp nhất và nguyên tắc tài khoản chung. | Phê duyệt hệ thống tài khoản pháp định, kỳ, thuế, báo cáo và khóa sổ. | Ghi nhận chứng từ, đối chiếu và cung cấp hồ sơ theo phân quyền. |
| **Thuế và hóa đơn** | Đặt chuẩn quản trị, dữ liệu và tích hợp chung; theo dõi thay đổi có ảnh hưởng nhiều đơn vị. | Chịu trách nhiệm xác minh cấu hình theo nghĩa vụ của pháp nhân và phê duyệt nội dung liên quan. | Thực hiện quy trình phát hành/điều chỉnh theo hướng dẫn đã được duyệt. |
| **Dữ liệu chủ** | Định nghĩa mô hình, quy tắc mã, trường chung, chất lượng và chủ sở hữu dữ liệu tập đoàn. | Xác nhận thông tin pháp lý và trường thuộc pháp nhân. | Đề nghị tạo/sửa, xác minh thực tế và duy trì dữ liệu được giao. |
| **Kho và logistics** | Đặt chuẩn mã kho, trạng thái, báo cáo, kiểm soát và cách đo hiệu suất. | Quyết định mô hình kho thuộc pháp nhân, ràng buộc sở hữu và phân bổ chi phí. | Bố trí vị trí, lịch nhận, kiểm kê, điều phối và xử lý tác vụ. |
| **Phân quyền** | Ban hành chuẩn vai trò, nguyên tắc truy cập liên công ty và phân nhiệm. | Phê duyệt người dùng và quyền đối với sổ/dữ liệu của pháp nhân. | Quản lý yêu cầu cấp quyền theo quy trình, không tự nâng quyền quản trị. |
| **Báo cáo** | Chốt KPI và báo cáo hợp nhất, định nghĩa chỉ tiêu dùng chung. | Xác nhận báo cáo pháp định, báo cáo quản trị riêng và trách nhiệm ký. | Dùng dashboard/tác vụ được cấp và kiểm tra chất lượng đầu vào. |
| **Bản địa hóa** | Phê duyệt chiến lược quốc gia, bộ phiên bản và nguyên tắc dùng tiện ích. | Xác minh yêu cầu ngôn ngữ, tiền tệ, thuế, chứng từ và lưu trữ áp dụng. | Kiểm thử cách hiển thị, biểu mẫu và khả năng sử dụng tại hiện trường. |
| **Go-live và hỗ trợ** | Phê duyệt tiêu chí chung, wave plan, mức sẵn sàng và quản trị rủi ro. | Ký nhận sẵn sàng sổ sách, người dùng và quy trình pháp nhân. | Diễn tập, xác nhận tồn/số liệu địa điểm và trực hỗ trợ. |

### 5.1. Ví dụ cụ thể: tài khoản kế toán và mapping hợp nhất

Tập đoàn có thể yêu cầu mọi pháp nhân dùng một **khung tài khoản quản trị chung** để báo cáo doanh thu, giá vốn, phải thu và tồn kho theo cùng định nghĩa. Tuy nhiên, từng pháp nhân có thể cần tài khoản chi tiết hoặc mã thuế riêng theo chế độ áp dụng. Thiết kế phù hợp có thể là:

- Tập đoàn sở hữu danh mục tài khoản group và quy tắc mapping.
- Pháp nhân xác nhận hệ thống tài khoản pháp định và mapping có đầy đủ, đúng bản chất giao dịch hay không.
- Kế toán địa phương ghi nhận chứng từ theo quyền và kiểm tra các giao dịch ngoại lệ.
- Nhóm hợp nhất kiểm tra các tài khoản chưa map, số dư liên công ty và khác biệt kỳ.

Không buộc pháp nhân ghi mọi giao dịch vào một tài khoản chung nếu điều đó làm mất yêu cầu pháp định. Cũng không để từng công ty tự định nghĩa KPI doanh thu khác nhau rồi cộng thẳng thành báo cáo tập đoàn.

### 5.2. Ví dụ cụ thể: thay đổi tài khoản ngân hàng nhà cung cấp

Tập đoàn có thể quy định quy trình xác minh thay đổi thông tin thanh toán, nguyên tắc kiểm tra độc lập và trường dữ liệu chuẩn. Pháp nhân là bên xác nhận quan hệ hợp đồng và tài khoản được sử dụng để thanh toán. Nhân viên địa phương chỉ được tạo yêu cầu thay đổi; người xác minh phải độc lập với người đề nghị; người duyệt thanh toán có thẩm quyền riêng. Không cấp cho một người quyền tự tạo, tự xác minh, tự gỡ khóa và tự thanh toán.

Quy tắc này bảo đảm quyền quyết định về chính sách được tập trung, trong khi trách nhiệm pháp nhân và thao tác địa phương được kiểm soát rõ.

## 6. Phân định quyết định theo từng loại quy trình

### 6.1. Mua hàng đến thanh toán (Procure-to-Pay)

- **Tập đoàn:** chính sách mua, danh mục hàng hóa/dịch vụ dùng chung, nguyên tắc nhà cung cấp, mức phê duyệt tối thiểu, quy tắc đối chiếu PO–nhận–hóa đơn và báo cáo mua.
- **Pháp nhân:** thẩm quyền ký hợp đồng, tài khoản phải trả, thuế/hóa đơn, ngân hàng và hạn mức theo ủy quyền pháp nhân.
- **Địa phương:** lập yêu cầu mua, nhận hàng, xác nhận số lượng/chất lượng, xử lý giao thiếu và theo dõi đơn hàng.

Nếu đơn vị địa phương muốn mua ngoài hợp đồng tập đoàn, phải biết đó là quyền mua trong hạn mức hay ngoại lệ chính sách; ghi rõ người duyệt, lý do, nhà cung cấp, tác động dữ liệu và kiểm soát.

### 6.2. Bán hàng đến thu tiền (Order-to-Cash)

- **Tập đoàn:** chính sách tín dụng, nguyên tắc giá/chiết khấu, định nghĩa doanh thu, quản lý khách hàng dùng chung và KPI.
- **Pháp nhân:** hợp đồng bán, điều khoản thuế/hóa đơn, hạn mức và quyền xử lý công nợ thuộc pháp nhân.
- **Địa phương:** tiếp nhận đơn, giao hàng, chăm sóc khách, ghi nhận bằng chứng giao và xử lý khiếu nại theo quy trình.

Nếu một khách hàng mua từ nhiều pháp nhân, phải quyết định khách hàng là bản ghi dùng chung hay có hồ sơ theo từng pháp nhân; các trường pháp lý, điều khoản tín dụng và người liên hệ phải có nguồn chuẩn rõ. Không gộp công nợ pháp nhân A và B chỉ vì cùng mã khách hàng ở cấp tập đoàn.

### 6.3. Quản lý tồn kho và vận chuyển

- **Tập đoàn:** chuẩn mã hàng, đơn vị tính, định nghĩa tồn, trạng thái chất lượng, quy tắc kiểm kê và KPI vòng quay.
- **Pháp nhân:** sở hữu hàng, cách ghi nhận giá vốn, kho thuộc sổ nào và xử lý giao dịch liên công ty.
- **Địa phương:** vị trí, kiện/lô, lịch nhận xuất, bố trí ca, kiểm kê và xử lý chênh lệch theo ngưỡng được giao.

Chênh lệch tồn vượt ngưỡng không được tự điều chỉnh chỉ để khớp báo cáo. Địa phương ghi nhận bằng chứng, người có thẩm quyền pháp nhân duyệt điều chỉnh theo chính sách; nhóm dữ liệu/kế toán tập đoàn theo dõi xu hướng và ảnh hưởng hợp nhất.

### 6.4. Tài chính, khóa sổ và hợp nhất

Tập đoàn định nghĩa lịch báo cáo quản trị và mapping hợp nhất; pháp nhân chịu trách nhiệm sổ và báo cáo của mình. Nếu kỳ tài chính, đồng tiền chức năng hoặc quy tắc ghi nhận có khác biệt, thiết kế phải chỉ rõ cách quy đổi, điều chỉnh hợp nhất và thời điểm chốt. Nhóm địa phương cung cấp chứng từ, đối chiếu ngân hàng, công nợ và tồn đúng hạn; không tự thay đổi kỳ đã khóa hoặc bút toán đã duyệt.

## 7. Chuẩn chung và biến thể địa phương: phân loại trước khi cấu hình

Một hệ thống nhiều pháp nhân cần một **global template** đủ ổn định để tái sử dụng, nhưng phải có chỗ cho yêu cầu pháp lý và vận hành thực sự khác nhau. Có thể phân loại từng yêu cầu vào bốn nhóm:

| Loại | Mô tả | Cách xử lý |
|---|---|---|
| **Chuẩn bắt buộc** | Chính sách, dữ liệu, kiểm soát hoặc kiến trúc phải thống nhất. | Cấu hình chung, kiểm tra tuân thủ và không cho địa phương tự sửa. |
| **Tham số địa phương được phép** | Khác nhau trong giới hạn đã thiết kế, không làm thay đổi nguyên tắc kiểm soát. | Cho phép cấu hình theo pháp nhân/địa điểm; lưu khoảng giá trị và người được quyền. |
| **Ngoại lệ có phê duyệt** | Cần khác chuẩn vì nghĩa vụ địa phương hoặc lý do kinh doanh được chấp thuận. | Có hồ sơ, chủ sở hữu, đánh giá tác động, phê duyệt, ngày hiệu lực và rà soát định kỳ. |
| **Không cho phép** | Làm suy yếu bảo mật, phân nhiệm, tính toàn vẹn hoặc vi phạm chính sách/điều kiện bắt buộc. | Từ chối; nếu có yêu cầu pháp lý xung đột thì chuyển cấp pháp chế/ban chỉ đạo để thiết kế phương án kiểm soát khác. |

### 7.1. Kiểm tra một biến thể có thực sự cần thiết không

Với mỗi yêu cầu địa phương, hỏi:

1. Đây là **quy định bắt buộc**, yêu cầu hợp đồng, yêu cầu kiểm soát hay thói quen cũ?
2. Có thể đáp ứng bằng dữ liệu, tham số hoặc biểu mẫu địa phương mà không thay quy trình lõi không?
3. Biến thể có ảnh hưởng đến pháp nhân khác, báo cáo tập đoàn, giao dịch liên công ty hoặc tích hợp không?
4. Có thể duy trì bằng cấu hình được hỗ trợ hay phải sửa mã riêng?
5. Ai chịu trách nhiệm khi nâng phiên bản, kiểm thử hồi quy và xử lý lỗi?
6. Có ngày hết hạn hoặc điều kiện để bỏ biến thể không?

Nếu khác biệt chỉ do một đơn vị quen dùng mẫu Excel riêng, chưa đủ lý do để tạo một nhánh quy trình ERP khác. Nếu biểu mẫu hoặc trường dữ liệu bắt buộc theo nghĩa vụ địa phương, cần có bằng chứng và chủ chuyên môn xác nhận.

## 8. Bản địa hóa không chỉ là dịch giao diện

Trong triển khai nhiều quốc gia/pháp nhân, **localization** có thể gồm:

- Ngôn ngữ giao diện, định dạng ngày giờ, số thập phân, dấu phân cách, địa chỉ và biểu mẫu.
- Đồng tiền, đơn vị tính, quy tắc tỷ giá, đồng tiền giao dịch và đồng tiền chức năng.
- Thuế, hóa đơn điện tử, mã định danh, báo cáo và chứng từ theo yêu cầu áp dụng.
- Hệ thống tài khoản, mapping báo cáo, kỳ tài chính và cách xử lý khóa sổ.
- Định dạng thanh toán/ngân hàng, phương thức đối soát và giao thức với đối tác.
- Quy định lưu giữ, quyền truy cập, bảo vệ dữ liệu và vị trí lưu trữ khi có yêu cầu.
- Quy tắc số chứng từ, mẫu in, ngôn ngữ tài liệu và quy trình hỗ trợ tại địa phương.

### 8.1. Chia trách nhiệm localization

| Hạng mục | Tập đoàn | Pháp nhân | Địa phương |
|---|---|---|---|
| Chiến lược quốc gia và nền tảng | Quyết định quốc gia/đơn vị nằm trong lộ trình, sản phẩm và phiên bản được hỗ trợ. | Xác nhận pháp nhân cần tham gia và phạm vi nghĩa vụ. | Nêu lịch hoạt động và nhu cầu sử dụng thực tế. |
| Thuế/hóa đơn | Chuẩn dữ liệu, kiến trúc tích hợp và quản trị thay đổi. | Chịu trách nhiệm xác minh yêu cầu áp dụng và phê duyệt cấu hình pháp định. | Kiểm thử mẫu chứng từ, quy trình phát hành và xử lý ngoại lệ. |
| Ngôn ngữ/biểu mẫu | Chuẩn nhận diện, thuật ngữ dùng chung và nguyên tắc dịch. | Xác nhận thuật ngữ pháp lý, tên pháp nhân và nội dung bắt buộc. | Xác nhận dễ hiểu, dễ thao tác và đúng cách dùng tại hiện trường. |
| Tài khoản và báo cáo | Khung group account và mapping hợp nhất. | Xác nhận sổ pháp định và báo cáo riêng. | Xác nhận báo cáo vận hành và dữ liệu đầu vào. |
| Dữ liệu và lưu trữ | Kiến trúc, phân loại, tiêu chuẩn bảo vệ và quản trị tích hợp. | Xác nhận yêu cầu của pháp nhân, người được truy cập và nơi lưu theo nghĩa vụ. | Tuân thủ quyền và quy trình xử lý dữ liệu. |

Không để nhà cung cấp ERP tự quyết định rằng một gói localization “đủ tuân thủ”. Chủ chuyên môn của pháp nhân phải xác minh **phiên bản gói, phạm vi chức năng, kỳ cập nhật và nghĩa vụ còn phải xử lý**. Tương tự, bản dịch giao diện không chứng minh mẫu hóa đơn, báo cáo thuế hoặc sổ kế toán đã đáp ứng yêu cầu.

### 8.2. Ma trận cấu hình theo phạm vi áp dụng

Một tham số có thể thuộc một trong các phạm vi:

- **Toàn hệ thống/tập đoàn:** quy tắc mã, chuẩn bảo mật, ngôn ngữ quản trị chung.
- **Quốc gia hoặc localization package:** định dạng/logic dùng chung tại một quốc gia, khi có cơ sở và được quản trị.
- **Pháp nhân:** thông tin pháp lý, đồng tiền, tài khoản, thuế và quy tắc sổ riêng.
- **Địa điểm:** kho, vị trí, ca, máy in hoặc tuyến vận hành.
- **Người dùng/vai trò:** ngôn ngữ hiển thị, phạm vi dữ liệu, tác vụ được phép.

Không nên tạo một bản tùy biến riêng cho mỗi pháp nhân nếu một tham số cấu hình theo company đã đáp ứng. Cũng không nên đặt một giá trị cấp tập đoàn cho trường phải khác nhau theo pháp nhân, như mã số thuế hoặc tài khoản ngân hàng.

## 9. Dữ liệu chủ và quyền sở hữu dữ liệu trong mô hình nhiều pháp nhân

Một trong những nguồn xung đột lớn là **một đối tượng có nhiều người muốn sửa**. Cần quyết định ở cấp trường dữ liệu, không chỉ ở cấp bảng.

| Đối tượng | Chuẩn tập đoàn | Quyền/ trách nhiệm pháp nhân | Vai trò địa phương |
|---|---|---|---|
| Khách hàng | Mã định danh group, quy tắc trùng và trường phân loại chung. | Thông tin hợp đồng, điều khoản tín dụng và hồ sơ pháp lý của khách hàng với pháp nhân. | Đề nghị tạo/sửa địa chỉ giao hàng, liên hệ và thông tin tác nghiệp. |
| Nhà cung cấp | Chuẩn định danh, tiêu chí hồ sơ và quy tắc chống trùng. | Xác minh pháp lý, tài khoản nhận tiền và quan hệ mua bán của pháp nhân. | Đề nghị thay đổi, cung cấp chứng từ và phản hồi lỗi giao nhận. |
| Sản phẩm | Mã hàng group, thuộc tính chung, đơn vị chuẩn và phân loại. | Thuế/giá vốn hoặc thuộc tính pháp nhân cần riêng theo phạm vi áp dụng. | Vị trí lưu, tồn thực tế, nhãn và tham số vận hành được giao. |
| Tài khoản kế toán | Khung group và mapping hợp nhất. | Tài khoản pháp định, trạng thái mở/đóng và người được duyệt. | Ghi chứng từ theo vai trò, không tự sửa cấu trúc tài khoản. |
| Nhân viên/người dùng | Chuẩn định danh, chính sách truy cập và vai trò cơ sở. | Quan hệ lao động, pháp nhân chủ quản và quyền dữ liệu của công ty. | Yêu cầu cấp/thu hồi quyền khi đổi vị trí hoặc nghỉ việc. |

### 9.1. Xác định nguồn chuẩn và cách đồng bộ

Với mỗi trường, ghi:

1. **System of record:** hệ thống có thẩm quyền tạo/sửa.
2. **Data owner:** người chịu trách nhiệm về định nghĩa và chất lượng.
3. **Data steward:** người vận hành quy trình duy trì, kiểm tra và xử lý dữ liệu.
4. **Phạm vi chia sẻ:** tập đoàn, một số pháp nhân hay một địa điểm.
5. **Khóa định danh:** mã group, mã pháp nhân, mã hệ thống nguồn và quy tắc ánh xạ.
6. **Quy tắc đồng bộ:** chiều dữ liệu, tần suất, xử lý xung đột, lịch sử thay đổi và đối soát.

Ví dụ khách hàng có một mã group dùng để nhận diện cùng một tổ chức, nhưng từng pháp nhân có điều khoản thanh toán và hạn mức riêng. Không được dùng một hạn mức tổng để tự động cho phép bán chịu từ mọi công ty nếu chính sách tín dụng chưa cho phép. Khi hợp nhất dữ liệu, giữ được quan hệ **mã group ↔ mã khách hàng pháp nhân** và nguồn của từng trường.

### 9.2. Giao dịch liên công ty cần được thiết kế như quy trình đầu cuối

Khi pháp nhân A bán cho pháp nhân B, một sự kiện có thể tạo:

- Đơn bán và phải thu tại A.
- Đơn mua và phải trả tại B.
- Giao hàng, hàng đang đi đường, nhận hàng và chênh lệch thời điểm.
- Đối chiếu công nợ liên công ty, mapping tài khoản và loại trừ khi hợp nhất.

Tập đoàn định nghĩa chính sách và cách đối chiếu chung; hai pháp nhân xác nhận điều khoản, thời điểm ghi nhận và số dư của từng bên; kho địa phương ghi ngày giao/nhận thực. Cần có khóa liên kết giao dịch hai chiều để tránh một bên ghi mà bên kia không nhận được. Không để một công ty tự thay đổi ngày ghi nhận của công ty còn lại.

## 10. Phân quyền ERP theo cấp tập đoàn, pháp nhân và địa phương

Phân quyền cần phản ánh cả **phạm vi tổ chức** và **hành động được phép**:

| Nhóm vai trò | Phạm vi dữ liệu | Quyền điển hình | Kiểm soát |
|---|---|---|---|
| Quản trị tập đoàn | Dữ liệu tổng hợp hoặc các pháp nhân theo nhiệm vụ. | Quản trị chuẩn, báo cáo group, theo dõi cấu hình và trạng thái triển khai. | Không mặc nhiên được ghi sổ giao dịch pháp nhân hoặc tự phê duyệt thay công ty. |
| Kế toán pháp nhân | Sổ và giao dịch thuộc pháp nhân được giao. | Ghi nhận, đối chiếu, báo cáo và khóa kỳ theo vai trò. | Phân nhiệm lập–duyệt–ghi sổ; truy vết thay đổi. |
| Shared Services | Các pháp nhân nằm trong phạm vi dịch vụ được ủy quyền. | Nhập hóa đơn, đối chiếu, xử lý tác vụ chuẩn. | Tách người lập và người duyệt; giới hạn company access; log theo pháp nhân. |
| Quản lý địa điểm/kho | Kho và vị trí được giao. | Nhận, xuất, chuyển, kiểm kê và yêu cầu điều chỉnh. | Không truy cập kho khác hoặc thay đổi chính sách tài chính ngoài quyền. |
| Kiểm soát/kiểm toán | Dữ liệu cần để giám sát theo nhiệm vụ. | Xem báo cáo, log, chứng từ và ngoại lệ. | Quyền đọc độc lập, không sửa giao dịch được kiểm tra. |

Một tài khoản có vai trò tập đoàn không nên được cấp quyền rộng vô điều kiện chỉ để tiện hỗ trợ. Dùng quyền tạm thời có phê duyệt, giới hạn phạm vi và thời hạn khi cần xử lý sự cố. Quyền quản trị kỹ thuật không tự động đồng nghĩa quyền nghiệp vụ để duyệt thanh toán hoặc sửa số dư.

### 10.1. Ma trận phân nhiệm liên pháp nhân

Khi một trung tâm dịch vụ xử lý nhiều công ty, phải kiểm tra:

- Người tạo giao dịch cho pháp nhân A có được tự phê duyệt giao dịch đó không?
- Người quản trị dữ liệu group có thể sửa tài khoản ngân hàng của nhà cung cấp ở pháp nhân không?
- Người dùng của pháp nhân B có nhìn thấy giá mua, hợp đồng hoặc thông tin nhân sự của A không?
- Người kiểm toán có quyền đọc lịch sử nhưng không sửa không?
- Khi nhân viên chuyển từ công ty A sang B, quyền A được thu hồi và quyền B được cấp theo quy trình nào?

Các câu trả lời phải được chuyển thành ma trận quyền, test case dương/âm và log kiểm tra. Không chỉ thử người dùng có thể đăng nhập; phải thử **không thể truy cập hoặc phê duyệt vượt phạm vi**.

## 11. Cơ cấu quản trị quyết định và vai trò các hội đồng

Một mô hình quản trị tham khảo:

| Cơ chế/nhóm | Vai trò |
|---|---|
| **Steering Committee / Ban chỉ đạo** | Giải quyết xung đột lớn, phê duyệt phạm vi, ngân sách, rủi ro và ngoại lệ vượt thẩm quyền thông thường. |
| **Global Process Owners** | Sở hữu quy trình chung, chuẩn nghiệp vụ, KPI và quyết định thay đổi ảnh hưởng nhiều pháp nhân. |
| **Design Authority / Hội đồng thiết kế** | Kiểm tra tính nhất quán kiến trúc, dữ liệu, tích hợp, phân quyền, bản địa hóa và khả năng bảo trì. |
| **Legal Entity Controller / Đại diện kiểm soát pháp nhân** | Xác nhận yêu cầu sổ sách, thuế, báo cáo, thẩm quyền và điều kiện go-live của công ty. |
| **Local Process Lead / Key User** | Phản ánh thực tế địa phương, thử quy trình, hướng dẫn người dùng và xác nhận khả năng tác nghiệp. |
| **Data Governance Council** | Quy định nguồn chuẩn, chất lượng, mã, phạm vi chia sẻ và cách giải quyết xung đột dữ liệu. |
| **Security/Compliance** | Kiểm tra quyền, bảo vệ dữ liệu, phân nhiệm, truy vết và yêu cầu tuân thủ áp dụng. |
| **PMO / Quản lý triển khai** | Quản lý quyết định, phụ thuộc, lịch duyệt, change request và trạng thái sẵn sàng theo wave. |

Không phải dự án nào cũng cần tám hội đồng riêng. Có thể kết hợp chức năng trong một ban quản trị, nhưng **trách nhiệm quyết định và chuyên môn bắt buộc vẫn phải được ghi rõ**. Ví dụ, một cuộc họp thiết kế không thể tự thay thế xác nhận của kế toán trưởng pháp nhân về báo cáo pháp định nếu người này chưa tham gia hoặc chưa ủy quyền hợp lệ.

### 11.1. RACI mẫu cho quyết định nhiều cấp

RACI: **R** thực hiện, **A** chịu trách nhiệm cuối cùng/phê duyệt, **C** được tham vấn, **I** được thông báo. Mỗi quyết định cần có một A rõ ràng; nếu có nhiều phê duyệt bắt buộc, ghi rõ từng quyền phê duyệt thay vì để hai A chung chung.

| Quyết định | Group Process Owner / Data Governance | Pháp nhân | Local Ops | Kiến trúc/IT | Kiểm soát/Pháp chế | A duy nhất |
|---|---|---|---|---|---|---|
| Chuẩn quy trình mua chung | A/R | C | C | C | C | Group Process Owner |
| Cấu hình thuế pháp định của một pháp nhân | C | A | R/C | R | C | Người có thẩm quyền pháp nhân |
| Lịch kiểm kê kho trong giới hạn đã duyệt | I/C | C | A/R | I | C | Quản lý vận hành kho |
| Mã group và quy tắc trùng khách hàng | A/R | C | R | C | C | Group Data Governance |
| Chính sách truy cập dữ liệu liên công ty | A | C | I | R | C | Group Security Owner |
| Kiến trúc company/tenant và tích hợp | C | C | I | A/R | C | Enterprise Architect/IT Owner |
| Ngoại lệ khỏi chuẩn G0 | R/đề xuất | C | C | C | C | Steering Committee hoặc cấp được charter ủy quyền |

Đây chỉ là ví dụ. Trong dự án thật, thay cột vai trò bằng tên chức danh và thẩm quyền thực tế. Mỗi dòng có một A duy nhất; các phê duyệt chuyên môn bắt buộc (ví dụ ý kiến thuế/pháp chế hoặc kiểm soát bảo mật) được ghi thành **điều kiện phê duyệt bổ sung** trong charter, không gộp nhiều A vào một ô. Nếu một quyết định có tác động tới nhiều pháp nhân, cần xác định **ai đại diện lợi ích toàn tập đoàn** và **ai có quyền xác nhận nghĩa vụ riêng của từng pháp nhân**.

## 12. Quy trình xử lý một quyết định từ đề xuất đến cấu hình ERP

### Bước 1 – Ghi yêu cầu và phạm vi tác động

Tạo Decision ID hoặc Change ID; nêu vấn đề, mục tiêu, pháp nhân/địa điểm bị ảnh hưởng, thời hạn và bằng chứng nguồn. Không bắt đầu bằng giải pháp “hãy thêm một trường” nếu chưa biết vấn đề nghiệp vụ.

### Bước 2 – Phân loại cấp quyết định

Áp dụng G0/G1/E/L; xác định liệu có liên quan nghĩa vụ pháp lý, kiểm soát, dữ liệu xuyên công ty, tích hợp hoặc báo cáo group. Chỉ định người A và các bên C theo ma trận.

### Bước 3 – So sánh lựa chọn

Đánh giá ít nhất:

- Giữ chuẩn chung và thay đổi cách vận hành địa phương.
- Cấu hình tham số theo pháp nhân/địa điểm.
- Bổ sung localization hoặc tích hợp được duy trì.
- Phát triển riêng/ngoại lệ có thời hạn.
- Loại khỏi phạm vi hiện tại với phương án vận hành tạm thời được kiểm soát.

Đánh giá tác động đến chi phí, lịch, dữ liệu, phân quyền, báo cáo hợp nhất, bảo trì và nâng cấp.

### Bước 4 – Tham vấn và xác nhận chuyên môn

Process owner xác nhận nghiệp vụ; pháp nhân xác nhận nội dung thuộc trách nhiệm công ty; địa phương xác nhận khả năng vận hành; kiến trúc và bảo mật đánh giá tác động kỹ thuật/kiểm soát; tài chính/pháp chế/thuế tham gia khi phù hợp. Ghi rõ ai chưa phản hồi và liệu phản hồi đó có phải điều kiện bắt buộc.

### Bước 5 – Phê duyệt và ghi Decision Log

Biên bản ghi lựa chọn, lý do, người A, người tham vấn, ngày hiệu lực, pháp nhân/địa điểm áp dụng, phiên bản chuẩn và điều kiện còn mở. Không coi im lặng là đồng ý; không ghi một quyết định miệng thành baseline mà thiếu xác nhận theo cơ chế dự án.

### Bước 6 – Chuyển quyết định thành cấu hình và test

Đội ERP cấu hình đúng phạm vi; đội dữ liệu và tích hợp triển khai quy tắc; QA tạo test case chung và test case riêng; key user địa phương kiểm tra. Lưu quan hệ **Decision ID → yêu cầu → cấu hình → test → kết quả → người nghiệm thu**.

### Bước 7 – Theo dõi sau go-live

Giám sát ngoại lệ, giao dịch liên công ty, lỗi tích hợp, chất lượng dữ liệu và số yêu cầu địa phương. Đánh giá lại các biến thể đã được chấp thuận, loại bỏ biến thể không còn cần và cập nhật chuẩn khi có lý do chính đáng.

## 13. Mẫu Decision Log và hồ sơ ngoại lệ địa phương

### 13.1. Decision Log

| Trường | Ví dụ minh họa |
|---|---|
| Decision ID | DEC-INV-014 |
| Chủ đề | Cách quản lý vị trí lưu trữ cho kho K01 |
| Vấn đề | Kho cần nhiều vị trí và quản lý lô; chuẩn group đã quy định mã kho và mã hàng. |
| Cấp quyết định | L – tham số vận hành trong giới hạn; thay đổi chuẩn mã phải chuyển G0. |
| Phạm vi | Pháp nhân A, kho K01 |
| Lựa chọn | Địa phương bố trí mã vị trí theo quy ước đã duyệt, giữ nguyên mã hàng/lô group. |
| Lý do | Phù hợp bố trí vật lý, không ảnh hưởng báo cáo group hoặc định danh sản phẩm. |
| Bên tham vấn | Group warehouse owner, chủ dữ liệu, kiến trúc ERP. |
| Người A/phê duyệt | Trưởng vận hành kho theo ủy quyền |
| Tác động | Cấu hình vị trí, nhãn, đào tạo, kiểm kê và báo cáo vị trí |
| Bằng chứng | Sơ đồ kho, test nhận/xuất/chuyển/kiểm kê, đối soát tổng |
| Ngày hiệu lực/phiên bản | Ghi khi quyết định được duyệt |
| Ngày rà soát | Theo chu kỳ hoặc khi thay đổi bố trí kho |

### 13.2. Hồ sơ xin ngoại lệ khỏi chuẩn tập đoàn

| Trường | Câu hỏi cần trả lời |
|---|---|
| Exception ID | Mã duy nhất để truy vết. |
| Chuẩn bị xin khác | Quy định G0/G1 nào bị ảnh hưởng? |
| Phạm vi và lý do | Pháp nhân/địa điểm nào; yêu cầu pháp lý, hợp đồng hay vận hành nào? |
| Bằng chứng | Văn bản/chứng cứ, ý kiến chuyên môn và kết quả thử. |
| Phương án tối thiểu | Cách đáp ứng với mức khác biệt nhỏ nhất. |
| Kiểm soát bù | Làm sao giữ bảo mật, phân nhiệm, đối soát và báo cáo? |
| Tác động toàn cục | Dữ liệu, hợp nhất, tích hợp, chi phí, nâng cấp và đơn vị khác. |
| Người đề xuất và người A | Ai chịu trách nhiệm và ai có thẩm quyền phê duyệt? |
| Ngày hiệu lực/hết hạn | Khi nào bắt đầu và khi nào phải rà soát hoặc tự hết hiệu lực? |
| Điều kiện đóng | Khi nào có thể quay về chuẩn chung? |

Một ngoại lệ không có thời hạn hoặc không có chủ sở hữu sẽ trở thành **biến thể vĩnh viễn không được quản lý**. Đặt ngày rà soát để kiểm tra yêu cầu còn tồn tại, gói localization đã cập nhật chưa, hoặc quy trình chung đã có thể đáp ứng mà không cần tùy biến.

## 14. Quản trị triển khai theo wave cho nhiều pháp nhân

Khi triển khai theo nhiều đợt (*waves*), quyết định nào thuộc chuẩn group phải được chốt đủ sớm để tái sử dụng; quyết định nào riêng cho pháp nhân có thể hoàn tất trong giai đoạn chuẩn bị wave nhưng không được để đến sát go-live.

| Giai đoạn | Quyết định tập đoàn | Quyết định pháp nhân | Công việc địa phương |
|---|---|---|---|
| **Thiết kế template** | Chốt quy trình chung, kiến trúc, dữ liệu, vai trò, báo cáo và nguyên tắc localization. | Đưa yêu cầu pháp định, sổ sách và ràng buộc pháp nhân vào thiết kế. | Cung cấp hiện trạng và tình huống vận hành. |
| **Chuẩn bị wave** | Duyệt các biến thể có thể tái sử dụng, phiên bản template và điều kiện go-live chung. | Chốt tài khoản, thuế, ngân hàng, người ký, dữ liệu và báo cáo riêng. | Làm sạch dữ liệu, đào tạo key user, xác nhận kho và thiết bị. |
| **Kiểm thử/UAT** | Điều phối kịch bản liên pháp nhân, hợp nhất, phân quyền và tích hợp chung. | Ký nhận các kịch bản pháp định và nghiệp vụ của công ty. | Chạy kịch bản thực tế, ghi lỗi và xác nhận khả năng thao tác. |
| **Cutover/go-live** | Quản trị thứ tự, phụ thuộc, truyền thông và hỗ trợ cấp tập đoàn. | Chấp thuận chuyển đổi sổ và giao dịch của pháp nhân. | Kiểm kê, khóa giao dịch cũ, xác nhận tồn và trực hỗ trợ. |
| **Ổn định và wave sau** | Rút kinh nghiệm, cập nhật template và quản lý thay đổi có ảnh hưởng nhiều đơn vị. | Theo dõi chất lượng và đóng lỗi riêng của pháp nhân. | Xử lý ticket, phản hồi và cải tiến tác nghiệp. |

### 14.1. Không nhân bản template trước khi biết đâu là chuẩn

Nếu triển khai công ty đầu tiên rồi sao chép toàn bộ cấu hình sang công ty tiếp theo mà chưa tách **tham số group** khỏi **tham số pháp nhân**, có thể mang nhầm mã số thuế, tài khoản ngân hàng, tài khoản kế toán hoặc tuyến phê duyệt. Trước mỗi wave, cần:

1. So sánh manifest template với manifest pháp nhân đích.
2. Nạp bộ tham số và localization đúng pháp nhân, kiểm tra trường bắt buộc.
3. Xác nhận dữ liệu chủ, mapping, tài khoản và quyền.
4. Chạy hồi quy quy trình chung cùng các test địa phương.
5. Ký nhận theo đúng thẩm quyền trước cutover.

### 14.2. Quản lý phiên bản template

Mỗi thay đổi chuẩn phải có phiên bản, ngày hiệu lực, danh sách pháp nhân chịu tác động và kế hoạch áp dụng. Khi một wave đang UAT, không tự cập nhật template giữa chừng mà không đánh giá lại test. Cần phân biệt **lỗi cần sửa để đạt baseline** với **thay đổi chính sách**; hai việc có quy trình phê duyệt và tác động khác nhau.

## 15. Những rủi ro thường gặp trong quản trị nhiều đơn vị

| Rủi ro | Dấu hiệu | Biện pháp |
|---|---|---|
| Tập đoàn quyết mọi chi tiết | Quy trình không phù hợp nghĩa vụ pháp nhân hoặc phải xử lý ngoài hệ thống. | Phân định quyết định pháp lý/địa phương, yêu cầu pháp nhân ký nhận đúng phạm vi. |
| Mỗi pháp nhân tự tùy biến | Nhiều cách tạo dữ liệu, mã và báo cáo; chi phí nâng cấp cao. | Dùng global template, phân loại biến thể và quy trình ngoại lệ. |
| Nhầm pháp nhân với kho/chi nhánh | Sổ sách, tồn hoặc giao dịch nội bộ bị thiết kế sai ranh giới. | Xác minh mô hình pháp lý, tổ chức, sở hữu hàng và báo cáo trước cấu hình. |
| Shared Services có quyền quá rộng | Nhân viên nhập liệu có thể duyệt hoặc truy cập dữ liệu ngoài phạm vi. | Cấp quyền theo nhiệm vụ, pháp nhân, thời hạn và phân nhiệm. |
| Không rõ nguồn dữ liệu chuẩn | Hai công ty cùng sửa hồ sơ khách hàng/nhà cung cấp, phát sinh trùng. | Chốt owner/steward và quy tắc theo từng trường. |
| Localization chỉ dừng ở dịch thuật | Thuế, hóa đơn, báo cáo và lưu trữ chưa được xác minh. | Có chủ chuyên môn pháp nhân và test theo nghĩa vụ áp dụng. |
| Ngoại lệ không có ngày hết hạn | Biến thể phát sinh rồi tồn tại qua nhiều phiên bản. | Đặt thời hạn, người sở hữu, ngày rà soát và điều kiện quay lại chuẩn. |
| Không kiểm tra liên công ty | Một bên ghi giao dịch, bên kia không ghi hoặc sai kỳ. | Test đầu cuối hai pháp nhân, khóa liên kết, đối soát và loại trừ hợp nhất. |
| Thay đổi template không quản lý | Wave sau dùng cấu hình khác wave trước mà không biết. | Quản lý version, impact assessment và hồi quy. |

## 16. Ví dụ tình huống tổng hợp: tập đoàn có hai pháp nhân và ba kho

Giả sử Tập đoàn G có **Công ty A** và **Công ty B**, cùng sử dụng thương hiệu và ERP. Công ty A có kho **K01** và **K02**; Công ty B có kho **K03**. A và B có sổ kế toán và tài khoản ngân hàng riêng. Tập đoàn muốn chuẩn hóa mua hàng, mã hàng, nhà cung cấp và báo cáo hợp nhất.

### 16.1. Phân định các quyết định chính

| Quyết định | Cấp đề xuất | Cấp phê duyệt/chịu trách nhiệm | Cách triển khai |
|---|---|---|---|
| Chuẩn mã hàng và đơn vị tính | Group Data Owner | Group Data Governance | Một mã group, quy tắc chuyển đổi và kiểm soát tạo trùng. |
| Mã kho và vị trí | Group Warehouse Owner đặt chuẩn | Pháp nhân xác nhận kho thuộc công ty; quản lý kho duyệt vị trí | Mỗi kho có mã rõ, vị trí do địa phương quản lý trong quy ước. |
| Hệ thống tài khoản pháp định | Kế toán pháp nhân đề xuất | Kế toán trưởng/người có thẩm quyền của A hoặc B | Từng sổ công ty có tài khoản phù hợp; mapping sang group account. |
| Báo cáo hợp nhất | Group Finance | Group Controller | KPI, kỳ, tiền tệ báo cáo và mapping dùng chung. |
| Thuế và hóa đơn | Chuyên môn pháp nhân | Người có thẩm quyền pháp nhân sau xác minh chuyên môn | Cấu hình riêng theo yêu cầu áp dụng; tích hợp dữ liệu về báo cáo group. |
| Nhà cung cấp dùng chung | Group Procurement/Data | Chủ dữ liệu và pháp nhân xác minh quan hệ giao dịch | Hồ sơ định danh chung; tài khoản ngân hàng/điều khoản được xác minh theo quy trình. |
| Lịch kiểm kê | Quản lý kho đề xuất | Trưởng vận hành trong phạm vi ủy quyền | K01 và K02 có thể kiểm kê khác ngày; kết quả được đối soát theo kỳ chung. |
| Quyền Shared Services | Group Process Owner | Chủ dữ liệu/pháp nhân và bảo mật theo chính sách | Nhập liệu được ủy quyền; phê duyệt và truy cập theo pháp nhân. |

### 16.2. Xử lý xung đột về quy trình mua

Group Procurement muốn mọi PO dùng cùng tuyến duyệt; Công ty B có một loại mua khẩn cấp cần xử lý nhanh hơn. Địa phương đề nghị bỏ phê duyệt thứ hai cho tất cả đơn nhỏ. Nhóm thiết kế không nên chấp thuận ngay. Họ cần:

1. Xác định mua khẩn cấp là trường hợp nào, có yêu cầu pháp lý/hợp đồng hay chỉ do tổ chức.
2. Đo số lượng và giá trị giao dịch, rủi ro phân tách đơn, khả năng lợi dụng hạn mức.
3. Xem chuẩn group đã có cơ chế ủy quyền/duyệt nhanh có kiểm soát chưa.
4. Nếu cần khác biệt, xác định ngưỡng, nhóm hàng, người duyệt, nhật ký và thời hạn áp dụng.
5. Xin phê duyệt ngoại lệ đúng cấp; thử các ca trong hạn mức, vượt hạn mức, chia đơn và người lập tự duyệt.

Kết quả có thể là **giữ chuẩn chung nhưng cho phép một tuyến khẩn cấp giới hạn tại pháp nhân B**, có phê duyệt, kiểm soát hậu kiểm và ngày rà soát. Không nhất thiết tạo một workflow riêng cho mọi giao dịch của B.

### 16.3. Điều kiện sẵn sàng cho từng công ty

Tập đoàn có thể xác nhận template chung đã ổn định, nhưng **A và B vẫn cần sign-off riêng** cho:

- Thông tin pháp lý, tài khoản, thuế và báo cáo thuộc pháp nhân.
- Dữ liệu chủ và số dư mở, mapping và kết quả đối soát.
- Người dùng, vai trò, phân nhiệm và quyền truy cập.
- Tích hợp ngân hàng, hóa đơn, hệ thống kho hoặc đối tác địa phương.
- Kịch bản UAT, cutover, hỗ trợ và người có thẩm quyền ký nhận.

Nếu A đạt mà B chưa đạt điều kiện pháp định hoặc dữ liệu, có thể triển khai A theo wave đã duyệt; không mặc nhiên coi B sẵn sàng chỉ vì dùng cùng template.

## 17. Đo lường hiệu quả của mô hình quản trị

Sau go-live, theo dõi không chỉ số ticket mà cả chất lượng quyết định:

| Chỉ số | Cách đo gợi ý | Ý nghĩa |
|---|---|---|
| Tỷ lệ quyết định đúng hạn | Quyết định được phê duyệt trước hạn / tổng quyết định đến hạn. | Phản ánh tốc độ governance và nguy cơ chặn cấu hình. |
| Tỷ lệ ngoại lệ được quản lý đầy đủ | Ngoại lệ có owner, lý do, phê duyệt, ngày rà soát / tổng ngoại lệ. | Phát hiện biến thể không kiểm soát. |
| Số biến thể theo quy trình | Đếm cấu hình/quy trình khác template theo pháp nhân và lý do. | Theo dõi mức phân mảnh và chi phí duy trì. |
| Tỷ lệ lỗi do quyền/phạm vi dữ liệu | Sự cố truy cập sai, phê duyệt sai, lộ dữ liệu hoặc thiếu quyền theo pháp nhân. | Đánh giá chất lượng mô hình bảo mật và SoD. |
| Chất lượng dữ liệu dùng chung | Tỷ lệ trùng, thiếu trường, mã không map, giao dịch liên công ty không khớp. | Đánh giá hiệu quả quản trị dữ liệu group/entity. |
| Tỷ lệ test dùng chung tái sử dụng | Kịch bản group chạy đạt ở các wave / tổng kịch bản áp dụng. | Đo mức ổn định của global template. |
| Thời gian xử lý ngoại lệ | Từ lúc tạo yêu cầu đến quyết định/đóng. | Tìm điểm nghẽn giữa tập đoàn, pháp nhân và địa phương. |

Đặt ngưỡng theo rủi ro và đường cơ sở của dự án; không dùng số lượng ngoại lệ thấp làm mục tiêu tuyệt đối nếu thực tế có nghĩa vụ địa phương cần được đáp ứng. Mục tiêu là **ngoại lệ có lý do và được kiểm soát**, không phải ép mọi đơn vị giống nhau bằng mọi giá.

## 18. Bài tập áp dụng

Tập đoàn M có hai pháp nhân **M1** và **M2**. Mỗi công ty có sổ kế toán và tài khoản ngân hàng riêng; M1 có hai kho, M2 có một kho. Tập đoàn đang triển khai chung quy trình mua hàng, danh mục hàng hóa, báo cáo quản trị và mô hình quyền. Trong workshop, các đề xuất sau được đưa ra:

1. Tập đoàn muốn chuẩn hóa mã hàng, đơn vị tính và báo cáo tồn theo mã group.
2. M1 yêu cầu thêm trường thuế và mẫu chứng từ theo nghĩa vụ đã được chuyên môn của M1 xác nhận.
3. Quản lý kho M2 muốn tự thay phương pháp giá vốn vì báo cáo địa phương đang khác.
4. Trung tâm dịch vụ chung muốn nhập hóa đơn cho cả M1 và M2, đồng thời tự duyệt thanh toán để giảm thời gian xử lý.
5. Kho thứ hai của M1 muốn thay lịch kiểm kê hằng tháng thành lịch luân phiên theo nhóm hàng.
6. M2 muốn giữ một tiện ích riêng để đáp ứng biểu mẫu địa phương, nhưng chưa có đánh giá phí bảo trì và tương thích khi nâng cấp.

**Yêu cầu:**

- Phân loại mỗi đề xuất vào G0, G1, E, L hoặc yêu cầu ngoại lệ.
- Xác định ai là người chịu trách nhiệm cuối cùng và ai cần tham vấn/phê duyệt chuyên môn.
- Nêu bằng chứng cần có trước khi cấu hình.
- Với đề xuất số 4 và 6, chỉ rõ rủi ro nếu chấp thuận mà không có kiểm soát.
- Đề xuất cách ghi ít nhất hai quyết định vào Decision Log.

### Gợi ý tự đối chiếu

| Đề xuất | Phân loại hợp lý | Người A/đầu mối phê duyệt | Bằng chứng và kiểm soát |
|---|---|---|---|
| **1. Mã hàng/đơn vị/báo cáo group** | G0 hoặc G1 tùy charter; chuẩn group bắt buộc. | Group Data Owner/Group Finance theo từng phần. | Từ điển dữ liệu, mapping, test trùng và báo cáo cùng định nghĩa. |
| **2. Thuế/mẫu chứng từ M1** | E trong khung localization, có tham vấn G1. | Người có thẩm quyền M1 sau xác nhận chuyên môn thuế/kế toán. | Bằng chứng yêu cầu, mẫu chứng từ, test phát hành và tác động báo cáo group. |
| **3. Tự đổi phương pháp giá vốn** | Không được tự quyết ở L; E/G1 hoặc ngoại lệ tùy chính sách tài chính group và nghĩa vụ pháp nhân. | Group Finance và kế toán trưởng M2 cùng phê duyệt theo thẩm quyền. | Phân tích ảnh hưởng tồn, giá vốn, hợp nhất, chuyển đổi và kiểm thử. |
| **4. Shared Services tự nhập và duyệt** | Nhập liệu có thể là quyền vận hành theo ủy quyền; tự duyệt thanh toán là thay đổi kiểm soát, không tự cho phép. | Pháp nhân sở hữu khoản chi và kiểm soát nội bộ; group policy owner xác nhận chuẩn. | Ma trận SoD, quyền theo company, log, phê duyệt độc lập và test âm. |
| **5. Lịch kiểm kê kho** | L trong ngưỡng chính sách group/entity. | Quản lý kho/đầu mối vận hành M1 theo ủy quyền. | Kế hoạch kiểm kê, phân tầng hàng, cách khóa giao dịch và đối soát. |
| **6. Tiện ích địa phương** | Ngoại lệ hoặc localization được phê duyệt; có thể là E/G1. | M2 đề xuất; Design Authority/kiến trúc và chủ chuyên môn group duyệt tác động chung. | Bản quyền, phí, tương thích, nhà bảo trì, test hồi quy, bảo mật và phương án bỏ tiện ích. |

Rủi ro số 4 là người nhập có thể tự tạo và giải ngân, làm mất kiểm soát độc lập và tăng nguy cơ truy cập sai pháp nhân. Rủi ro số 6 là phụ thuộc nhà cung cấp tiện ích, không tương thích khi nâng bản và làm tăng số biến thể. Chỉ chấp thuận khi có chủ sở hữu, chi phí vòng đời, điều kiện vận hành và lịch rà soát.

## 19. Checklist trước khi chốt mô hình quyền quyết định

- [ ] Đã phân biệt rõ tập đoàn, pháp nhân, chi nhánh, kho, bộ phận và shared services chưa?
- [ ] Mỗi quyết định có cấp G0/G1/E/L hoặc quy trình ngoại lệ rõ chưa?
- [ ] Đã phân biệt quyền đặt chính sách, phê duyệt, cấu hình, thực hiện và giám sát chưa?
- [ ] Chuẩn group có phạm vi, phiên bản, người sở hữu và cơ chế thay đổi chưa?
- [ ] Pháp nhân đã xác nhận yêu cầu sổ sách, thuế, ngân hàng, hợp đồng, báo cáo và lưu trữ thuộc trách nhiệm mình chưa?
- [ ] Địa phương biết tham số nào được tự quyết, giới hạn giá trị và quyền nào không được thay đổi chưa?
- [ ] Localization có chủ chuyên môn, bằng chứng, phạm vi phiên bản và test theo từng pháp nhân chưa?
- [ ] Dữ liệu có owner/steward, nguồn chuẩn theo trường, mã liên kết và quy tắc đồng bộ chưa?
- [ ] Giao dịch liên công ty có test đầu cuối, khóa tham chiếu, đối soát và xử lý lệch kỳ chưa?
- [ ] Shared Services có phân quyền theo pháp nhân, phân nhiệm, thời hạn và nhật ký chưa?
- [ ] Ngoại lệ có lý do, tác động, người duyệt, kiểm soát bù, ngày hết hạn và điều kiện quay lại chuẩn chưa?
- [ ] Mỗi pháp nhân có cổng UAT/go-live và sign-off riêng theo phạm vi trách nhiệm chưa?
- [ ] Các quyết định đã được liên kết với cấu hình, test case, tài liệu đào tạo và wave plan chưa?

**Đầu ra cần đạt:** một mô hình quản trị quyết định nhiều cấp được phê duyệt, gồm ma trận quyền tập đoàn–pháp nhân–địa phương, chuẩn quy trình và localization, trách nhiệm dữ liệu/phân quyền, Decision Log, hồ sơ ngoại lệ và cổng sẵn sàng theo từng wave. Khi quyền quyết định được phân định đúng, ERP có thể giữ được chuẩn chung để hợp nhất và kiểm soát, đồng thời đáp ứng nghĩa vụ riêng của pháp nhân và nhu cầu vận hành tại từng địa điểm.
