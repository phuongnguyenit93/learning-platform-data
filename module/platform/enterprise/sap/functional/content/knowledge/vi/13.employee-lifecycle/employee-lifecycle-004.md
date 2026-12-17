# Kiểm chứng yêu cầu tuyển dụng, đề nghị tuyển, onboarding và tạo hồ sơ nhân viên không trùng định danh

## 1. Mục tiêu và cách sử dụng bài học

Một yêu cầu tuyển dụng được duyệt chưa đồng nghĩa một ứng viên đã được chọn. Một đề nghị tuyển được duyệt nội bộ chưa chứng minh ứng viên đã chấp nhận. Onboarding đã khởi tạo chưa chứng minh hire đã hoàn tất. Và dù hệ thống cấp được một mã nhân viên mới, vẫn có thể đã tạo người trùng với hồ sơ tồn tại trước đó.

Người làm SAP Functional phải nối những mốc đó thành một chuỗi bằng chứng. Bài học thuộc chương **Vòng đời nhân sự**, tập trung kiểm chứng quy trình và dữ liệu, từ nhu cầu tuyển đến hồ sơ nhân viên có định danh đúng. Mối liên hệ với tài chính và kiểm soát chi phí được dùng để kiểm tra hệ quả của dữ liệu tổ chức, không thay thế kiểm chứng đầu nguồn.

Sau bài học, người học cần:

- Phân biệt yêu cầu tuyển dụng, hồ sơ ứng viên, lần ứng tuyển, offer, quy trình onboarding và hồ sơ việc làm.
- Kiểm tra đúng phiên bản thông tin đã được duyệt và được truyền sang bước tiếp theo.
- Phân biệt trùng mã kỹ thuật, trùng con người, trùng employment và gửi lại cùng quyết định.
- Xây dựng kiểm thử hire mới, khớp người đã tồn tại, dữ liệu thiếu, gửi lại và lỗi tích hợp.
- Dùng ca HR-07 để chứng minh một nhân viên có hai phân công theo thời gian, không trở thành hai nhân viên.

Bài dùng thuật ngữ và ví dụ công cụ của SAP SuccessFactors Recruiting, Onboarding và Employee Central. Nếu doanh nghiệp hoàn tất hire tại SAP HCM hoặc HRIS khác, phải thay bằng luồng và công cụ được triển khai, giữ nguyên mục tiêu kiểm chứng. Không giả định mọi hệ dùng cùng màn hình, cùng nhãn trạng thái hoặc cùng cơ chế kiểm trùng.

**Ca thực hành chính:** HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm, mã ngữ cảnh **nhan-su-tien-luong**. Dữ liệu là giả lập, dùng giờ Việt Nam và VND. Không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật. Kết quả trong bài là kết quả mong đợi từ đề, không phải kết quả đã quan sát trên SAP.

## 2. Lập chuỗi đối tượng trước khi kiểm tra màn hình

### 2.1. Mỗi đối tượng có một mục đích riêng

| Đối tượng | Ý nghĩa nghiệp vụ | Điều chưa thể kết luận chỉ từ đối tượng này |
|---|---|---|
| Job requisition | Nhu cầu tuyển, tổ chức và quy trình xét duyệt | Chưa chứng minh đã tuyển đủ người |
| Candidate profile | Hồ sơ một ứng viên trong hệ tuyển dụng | Chưa chứng minh đã có một application cụ thể hoặc đã hire |
| Job application | Một lần ứng tuyển vào một requisition | Chưa chứng minh ứng viên chấp nhận offer |
| Offer approval/details | Nội dung đề nghị và phê duyệt nội bộ | Chưa đồng nghĩa đã gửi hoặc đã được ứng viên chấp nhận |
| Offer letter/contract theo phạm vi | Tài liệu trao đổi đề nghị tuyển | Chưa chứng minh đã tạo hồ sơ nhân viên |
| Onboarding process | Quy trình chuẩn bị, thu thập và rà soát thông tin | Chưa chứng minh mọi bước hire đã hoàn tất |
| Person | Con người trong mô hình dữ liệu core HR | Không tự nói có bao nhiêu quan hệ việc làm |
| Employment | Quan hệ việc làm theo mô hình và kịch bản | Không đồng nghĩa một bản ghi phân công trong mọi hệ |
| User account | Định danh phục vụ truy cập theo hệ | Không tự chứng minh quyền nghiệp vụ đúng |
| Assignment theo hiệu lực | Thông tin phân công theo từng khoảng ngày | Không tự tạo một con người mới |

Candidate profile có thể tồn tại độc lập với requisition và được dùng cho các cơ hội tuyển dụng khác nhau. Vì vậy cần giữ quan hệ candidate–application–requisition; không đếm tất cả hồ sơ ứng viên thành nhân viên. [SAP Help — Candidate Profile in SAP SuccessFactors](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/candidate-profile-in-sap-successfactors)

### 2.2. Chuỗi kiểm chứng khái niệm

~~~text
Nhu cầu tuyển và phạm vi được duyệt
    → requisition đúng
    → application được chọn
    → offer đúng phiên bản, đủ phê duyệt và phản hồi
    → bàn giao onboarding/hire đúng người
    → kiểm tra hồ sơ đã tồn tại
    → hoàn tất hire tại hệ nguồn core HR
    → liên hệ định danh và kiểm dữ liệu ở hệ nhận
~~~

Chuỗi này không quy định mọi doanh nghiệp bắt buộc đi qua Onboarding. SAP có mô tả tích hợp Recruiting với employee records trong Employee Central. Nếu dùng luồng trực tiếp đó, phải kiểm mốc bàn giao và mapping tương ứng. [SAP Help — Integration of Recruiting with Employee Records in Employee Central](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/integration-of-recruiting-with-employee-records-in-employee-central?q=default+job+information+during+rehire)

Trong tài liệu kiểm thử, chọn một đường chính cho từng nhóm trường hợp. Không cho cùng một application đi song song qua hai đường tạo hire mà không có quyết định về quyền sở hữu và chống tạo trùng.

### 2.3. Xác nhận hệ thống và phiên bản trước khi thao tác

Ghi lại sản phẩm/release, loại Onboarding đang dùng, nơi hoàn tất hire, phạm vi dữ liệu, phân quyền và phương án tích hợp. Không dùng hướng dẫn Onboarding 1.0 cho Onboarding khác hoặc áp dụng cơ chế EC cho một HRIS ngoài phạm vi.

Các tài liệu nguồn của bài mô tả những khả năng tại phiên bản được công bố. Ca HR-07 dùng mốc tháng 7–9/2026 để học nghiệp vụ; đó không phải tuyên bố một tính năng xuất hiện sau thời điểm ấy đã được vận hành trong ca. Khi tái hiện, dùng tài liệu phù hợp phiên bản môi trường học tập.

## 3. Kiểm chứng yêu cầu tuyển dụng

### 3.1. Kiểm tra nội dung của nhu cầu

Một requisition hợp lệ cần được đối chiếu với yêu cầu nghiệp vụ đã được duyệt. Bộ trường thực tế phụ thuộc thiết kế, nhưng người kiểm chứng cần biết:

- Tuyển cho pháp nhân, đơn vị và địa điểm nào.
- Tuyển cho job hoặc position nào nếu có dùng Position Management.
- Số lượng cần tuyển, loại lao động và khoảng thời gian cần người theo yêu cầu.
- Hiring manager, recruiter và những người tham gia có đúng không.
- Trạng thái xét duyệt, những bước còn chờ và phiên bản nội dung đang có hiệu lực.
- Các mã tổ chức được chọn có tồn tại và đúng phạm vi không.

Không tạo một position tùy ý chỉ để hoàn thiện hình thức của ca nếu hệ thống không triển khai theo mô hình position. Ngược lại, nếu requisition phải liên hệ một position đã được duyệt, trường hiển thị tên chức danh giống nhau chưa đủ chứng minh đúng khóa.

### 3.2. Template, route map và quyền có tác động nghiệp vụ

SAP mô tả job requisition dựa trên configuration template và route map. Trường được xem hoặc sửa phụ thuộc trạng thái và quyền; route map xác định quy trình phê duyệt của template. [SAP Help — Job Requisitions in SAP SuccessFactors](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/025f199fb0ca4b65b8ac1ee2944d22c4.html)

Do đó, kiểm thử không chỉ hỏi “đã bấm Approve chưa”. Cần xác nhận:

| Phần kiểm | Kết quả cần chứng minh |
|---|---|
| Template được dùng | Đúng bộ trường và quy trình của nhóm tuyển |
| Route map/người duyệt | Đúng người và các bước yêu cầu |
| Trường bắt buộc | Không thể đi tiếp với dữ liệu nghiệp vụ thiết yếu còn thiếu |
| Quyền sửa | Chỉ vai trò được giao sửa nội dung tại bước thích hợp |
| Lịch sử | Có người, thời điểm và hành động đủ truy vết |
| Kết quả cuối | Nhu cầu đủ điều kiện chuyển bước theo quy trình |

Các tiêu chí phải xuất phát từ thiết kế được duyệt. Không kết luận SAP mặc định cấm tự duyệt hoặc tự động yêu cầu duyệt lại mọi trường bị sửa. Nếu doanh nghiệp yêu cầu các kiểm soát đó, phải cấu hình và thử đúng nhánh.

### 3.3. State, status và đăng tuyển là các khái niệm cần phân biệt

Trong Recruiting có state và status của requisition. Không coi một nhãn trạng thái tùy chỉnh là bằng chứng độc lập cho mọi điều kiện xét duyệt. Tài liệu SAP cũng phân biệt các ngày tạo, duyệt và các trường ngày dùng cho chỉ số tuyển dụng. [SAP Help — Requisition State and Status](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/requisition-state-and-status?locale=en-US%2Cen-US)

Một requisition được đăng còn có trạng thái và lịch đăng riêng. SAP nêu chỉ requisition ở approved state mới được đăng trong quy trình được mô tả. Khi kiểm thử, đọc cả phạm vi đăng và thời hạn; đừng chỉ chụp trang có tên vị trí. [SAP Help — Posting a Requisition](https://help.sap.com/docs/SAP_SUCCESSFACTORS_RECRUITING/8477193265ea4172a1dda118505ca631/1ba7761c40924c3ab8d919b6656b96ed.html)

Nếu yêu cầu bài kiểm không bao gồm đăng tuyển, ghi rõ giới hạn. Một ca kiểm hire từ application đã có sẵn có thể không tái thực hiện đăng tuyển, nhưng phải có dữ liệu đầu vào và bằng chứng nguồn phù hợp.

## 4. Kiểm chứng ứng viên, application và đề nghị tuyển

### 4.1. Đúng người và đúng lần ứng tuyển

Người kiểm chứng phải giữ ít nhất ba quan hệ:

~~~text
Một candidate
    → có thể có nhiều application
Một application
    → liên hệ đúng requisition
Quyết định tuyển/hire
    → liên hệ application được lựa chọn theo quy trình
~~~

Không chỉ tra tên ứng viên rồi mở offer đầu tiên tìm được. Cần đối chiếu khóa application, requisition và phiên bản offer. Nếu ứng viên chuyển từ một nhu cầu sang nhu cầu khác, phải có dấu vết giải thích; không sửa chuỗi tham chiếu bằng tay trong báo cáo để làm chúng có vẻ khớp.

Những ứng viên trùng tên là ca kiểm âm hữu ích. Hệ phải cho phép người có quyền kiểm chứng đủ dữ liệu để quyết định, nhưng không được gộp hai người chỉ vì cùng họ tên.

### 4.2. Tách ba mốc của offer

SAP mô tả việc lập offer details và duyệt nội bộ, sau đó tạo offer letter hoặc employment contract để ứng viên chấp nhận hay từ chối. Đó là các phần khác nhau của quy trình. [SAP Help — Job Offers in SAP SuccessFactors](https://help.sap.com/docs/SAP_SUCCESSFACTORS_RECRUITING/8477193265ea4172a1dda118505ca631/ed931c23d881430a948e706e20c0156d.html?locale=en-us)

| Mốc | Cần kiểm chứng |
|---|---|
| Nội dung đã được lập | Mức tiền, tần suất, tiền tệ, ngày vào làm và tổ chức theo phạm vi |
| Nội dung đã được duyệt nội bộ | Đúng phiên bản, đúng người có thẩm quyền và kết quả |
| Đã gửi/được chấp nhận theo quy trình | Bằng chứng phản hồi, trạng thái hoặc tài liệu được lưu |

Trong một triển khai có offer approval, cấu hình bật chức năng này là một điều kiện riêng. Không suy từ việc thấy một tài liệu offer rằng hệ đã thực thi quy trình duyệt nội bộ. [SAP Help — Enabling Offer Approvals](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/enabling-offer-approvals)

Ví dụ một đề nghị ghi “30.000.000 VND/tháng” và bản truyền chỉ có số 30.000.000 mà không có currency/frequency thì chưa đủ. Nếu ngày bắt đầu thay đổi sau khi ứng viên phản hồi, cần xác định nội dung được duyệt và chuyển đi là phiên bản nào.

### 4.3. Thử thay đổi sau phê duyệt

Không nên chỉ kiểm một đường thành công. Hãy thử trong phạm vi thiết kế:

- Đề nghị bị từ chối nội bộ.
- Ứng viên từ chối hoặc rút lui.
- Ngày vào làm đổi sau bước phê duyệt.
- Mức thù lao hoặc đơn vị đổi sau khi đã tạo tài liệu.
- Người không có quyền cố sửa một trường nhạy cảm.
- Cùng ứng viên có hai application nhưng chỉ một quyết định tuyển hiện hành.

Kết quả mong đợi phải nêu rõ bước bị chặn, bước cần duyệt lại hoặc đường xử lý được hỗ trợ. Không mặc định tất cả thay đổi đều tự làm lại workflow. Phải tìm quy tắc thực tế và chứng minh nó đáp ứng yêu cầu.

### 4.4. Kiểm tra điều kiện chuyển bước

Các nhãn “Offer”, “Ready to Hire” và “Hired” phải được hiểu trong đúng application status set và luồng tích hợp. Trong tích hợp Recruiting–EC được SAP mô tả, nguồn offer approval có liên quan đến danh sách pending hires. Việc dịch nhãn sang tiếng Việt không làm thay đổi điều kiện bên dưới.

Bằng chứng tối thiểu nên gồm application được chọn, nội dung đã duyệt, phản hồi của ứng viên theo quy trình và dữ liệu đủ bàn giao. Không dùng riêng một email thông báo thành công để kết luận hồ sơ employee đã được ghi.

## 5. Kiểm chứng bàn giao sang Onboarding

### 5.1. Khởi tạo đúng application và đúng vai trò

Tài liệu tích hợp Recruiting với Onboarding hiện hành mô tả quyền khởi tạo, cấu hình Hirable/Hired và trạng thái phản hồi của yêu cầu. Người kiểm thử cần xác nhận ứng viên được khởi tạo ở trạng thái phù hợp, không chỉ thấy nút Initiate Onboarding. [SAP Help — Integrating Recruiting Management with Onboarding](https://help.sap.com/docs/SAP_SUCCESSFACTORS_ONBOARDING/c94ed5fcb5fe4e0281f396556743812c/integrating-sap-successfactors-recruiting-management-with-onboarding)

Các lớp kiểm gồm:

| Lớp | Câu hỏi |
|---|---|
| Quyền | Ai được khởi tạo từ application này? |
| Điều kiện | Application có đủ điều kiện của luồng không? |
| Định danh | Yêu cầu chỉ đúng candidate/application nào? |
| Dữ liệu | Payload hoặc kết quả mapping có đúng giá trị không? |
| Phản hồi | Yêu cầu còn pending, thất bại hay đã tạo quy trình? |
| Nghiệp vụ | Người mới và người tham gia có nhận đúng bước cần làm không? |

Nếu một lỗi mapping làm yêu cầu thất bại, không khởi tạo lại hàng loạt application để “thử cho đến khi được”. Trước hết giữ khóa và trạng thái, xác định có quy trình đích nào đã được tạo một phần, rồi dùng cách xử lý lại được hỗ trợ.

### 5.2. Mapping phải theo mã và ý nghĩa

SAP yêu cầu mapping các trường EC cần thiết với trường Recruiting cho luồng sang Onboarding. Data model, trường bắt buộc, kiểu dữ liệu và giá trị mã cần nhất quán; nhãn hiển thị không phải luôn là mã phải truyền. [SAP Help — Mapping Data from Recruiting with Employee Central Entities](https://help.sap.com/docs/SAP_SUCCESSFACTORS_ONBOARDING/c94ed5fcb5fe4e0281f396556743812c/206e07fdf1e9495586f02b08bb2580f3.html)

Một ma trận kiểm thử nên ghi:

| Dữ liệu | Giá trị nguồn | Giá trị mong đợi ở đích | Quy tắc |
|---|---|---|---|
| Ngày hire | Ngày đã duyệt của quyết định | Cùng ngày nghiệp vụ | Không thay bằng ngày truyền |
| Công ty/pháp nhân | Mã nguồn theo thiết kế | Mã đích đã mapping | Không dùng tên gần giống |
| Đơn vị và cost center | Mã có hiệu lực | Đúng mã và khoảng hiệu lực | Kiểm phụ thuộc danh mục |
| Quản lý | Khóa người được chỉ định | Đúng đối tượng đích | Không ghép bằng tên |
| Thành phần thù lao | Số tiền và thông tin đi kèm | Đúng ý nghĩa đã duyệt | Giữ currency/frequency |
| Thông tin cá nhân | Giá trị đã rà soát | Đúng người, đúng trường | Theo quyền và phạm vi |

Bảng là mẫu kiểm chứng, không khẳng định mọi trường nêu trên phải cùng nằm trong một template hoặc endpoint. Chọn các entity được luồng hỗ trợ; đừng tạo trường tùy ý chỉ để điền đủ bảng.

### 5.3. Kiểm dữ liệu và nhiệm vụ trong Onboarding

Sau khởi tạo, kiểm tra đúng người được yêu cầu bổ sung thông tin, ai rà soát, ai duyệt và các nhiệm vụ cần thiết. Dữ liệu thu thập thêm cần được kiểm tra tại bước sẽ sử dụng nó.

Phải phân biệt:

- Một nhiệm vụ đã được đánh dấu hoàn tất.
- Dữ liệu onboarding đã đủ điều kiện chuyển sang hire.
- Hire đã hoàn tất ở hệ thống có thẩm quyền.
- Người đã đến ngày làm việc và có hiệu lực.
- Tài khoản và quyền ứng dụng đã được cấp đúng.

Hoạt động chào đón hoặc giao thiết bị có thể tiếp tục sau hire. Vì vậy không ép mọi nhiệm vụ trải nghiệm onboarding phải hoàn tất trước hire nếu quy trình thực tế không quy định như vậy. Tiêu chí phải theo loại nhiệm vụ và thiết kế.

### 5.4. Onboarding với HRIS khác

Nếu hire ở external HRIS, cần kiểm đường xuất dữ liệu và phản hồi trạng thái hire từ HRIS. SAP có hướng dẫn riêng cho phương án này, với phạm vi EC giới hạn để quản lý dữ liệu onboarding và các giới hạn chức năng. Không dùng việc thấy dữ liệu trong cấu trúc EC giới hạn để kết luận đã hire trong EC đầy đủ. [SAP Help — Integration of an External HRIS with Onboarding](https://help.sap.com/docs/SAP_SUCCESSFACTORS_ONBOARDING/c94ed5fcb5fe4e0281f396556743812c/bc23d1ecf58e42f098aeba1be20a4979.html?q=external+HRIS)

Điểm kết thúc nghiệp vụ phải được xác định tại hệ thực hiện hire. Một biên nhận xuất file không chứng minh hệ nhận đã tạo đúng người.


## 6. Kiểm trùng ở nhiều lớp

### 6.1. Trùng kỹ thuật và trùng nghiệp vụ

| Loại vấn đề | Ví dụ | Vì sao cần kiểm riêng |
|---|---|---|
| Trùng khóa kỹ thuật | Một User ID bị dùng cho hai hồ sơ không phù hợp | Có thể bị hệ thống từ chối dù người là khác nhau |
| Trùng con người | Cùng một người có hai Person ID ngoài ý muốn | Hai khóa khác nhau vẫn có thể tạo một người trùng |
| Trùng employment | Một quan hệ việc làm bị tạo lại khi gửi lại quyết định | Có thể nhân đôi đầu vào các quy trình tiếp theo |
| Trùng application/process | Khởi tạo hai quy trình cho cùng quyết định | Gây hai hàng pending hire hoặc hai chuỗi công việc |
| Trùng phân công | Hai bản ghi cùng hiệu lực bị tạo do gửi lại | Số người có thể đúng nhưng lịch sử phân công sai |
| Ghép nhầm người | Hai người trùng tên bị coi là một | Kiểm trùng quá mạnh có thể gây sai còn nghiêm trọng hơn |

Hệ thống cấp một ID chưa từng dùng chỉ giải quyết một phần trùng khóa. Nó không chứng minh người chưa tồn tại. Ngược lại, một cảnh báo khớp tên chỉ là tín hiệu để xác minh; không đủ để gộp người.

### 6.2. Bảng liên hệ khóa

Một bộ bằng chứng phải nối được các lớp sau, nếu chúng thuộc kiến trúc thực tế:

~~~text
Requisition
    ↔ application được chọn
    ↔ candidate
    ↔ quyết định tuyển / phiên bản
    ↔ onboarding process theo khóa hỗ trợ
    ↔ person
    ↔ employment
    ↔ user account
    ↔ khóa nhân viên ở hệ nhận
~~~

Không cần mọi chuỗi ký tự bằng nhau. Điều cần thiết là quan hệ đúng, ổn định và đủ truy vết. Message ID của lần truyền cần liên hệ quyết định nghiệp vụ, nhưng không được dùng thay khóa người.

Hãy lưu ý các cặp khác nhau:

- Một người có thể có nhiều application.
- Một người có thể có lịch sử hoặc nhiều employment theo kịch bản được hỗ trợ.
- Một employment có thể có nhiều khoảng Job Information/phân công.
- Một application không tự cấp quyền truy cập ứng dụng nghiệp vụ.
- Một tài khoản bị khóa không tự xóa lịch sử employment.

Trong HR-07, NV-07 là định danh nhân viên của ca, U-07 là mã đăng nhập. Hai khóa NV-07/A và NV-07/B mô tả các phân công theo thời gian. Không được tự gán chúng lần lượt thành hai person hoặc hai User ID.

### 6.3. Kiểm khớp trước khi tạo người

Employee Central có cấu hình Hire/Rehire và duplicate check trong Add New Employee. Tài liệu mô tả các tiêu chí liên quan họ tên, ngày sinh và national ID, cùng lựa chọn cấu hình. Phải kiểm tiêu chí thực tế trong môi trường, không giả định mọi đường nhập hoặc API tự dùng cùng một popup. [SAP Help — Creating the Hire/Rehire Configuration Object](https://help.sap.com/docs/successfactors-release-information/8e0d540f96474717bbf18df51e54e522/fcdc0335e45c48e9a5fe2b3effcda61e.html?locale=en-US)

Một quy trình xác minh có thể gồm:

1. Xác định tập hồ sơ phải được tìm: nhân viên hiện tại, người đã nghỉ hoặc các loại có liên quan theo giải pháp.
2. Dùng tiêu chí được cấu hình để tìm những hồ sơ có khả năng khớp.
3. Người có thẩm quyền đối chiếu các trường đủ để quyết định.
4. Ghi nhận là người khác, người đang làm, tái tuyển hoặc trường hợp cần kiểm thêm.
5. Chọn đúng kịch bản; không chọn tạo người mới chỉ để né lỗi.
6. Lưu lý do và kết quả trong bằng chứng phù hợp quyền truy cập.

Không cần đưa dữ liệu định danh nhạy cảm đầy đủ vào báo cáo lỗi. Có thể dùng dữ liệu giả và trường đã che theo chính sách môi trường; bằng chứng phải đủ chứng minh quyết định chứ không sao chép hồ sơ không cần thiết.

### 6.4. Rehire verification trong Onboarding

SAP mô tả pre-onboarding rehire verification được thực hiện trước khi tạo các bản ghi person, employment hoặc user cho người mới trong luồng tương ứng. Đây là một điểm kiểm khác với việc chỉ kiểm trùng khóa khi lưu employee. [SAP Help — Performing the Pre-Onboarding Rehire Verification](https://help.sap.com/docs/successfactors-release-information/8e0d540f96474717bbf18df51e54e522/d6e03a7452944b58a163b6e567d7b4ba.html?locale=en-US)

Nếu dữ liệu ban đầu chưa đủ để nhận ra người từng làm việc, có thể cần kiểm tra lại ở bước được giải pháp hỗ trợ sau khi thu thập thêm dữ liệu. Tài liệu test script của SAP mô tả một bước second rehire verification cho tình huống không phát hiện khớp ở bước đầu do thiếu dữ liệu. [SAP Help — Perform Second Rehire Verification](https://help.sap.com/docs/successfactors-onboarding/manage-onboarding-initiated-from-recruiting-test-script/perform-second-rehire-verification-optional?version=2605)

Không biến các tên bước này thành yêu cầu áp dụng cho mọi HRIS. Trước khi viết ca kiểm, xác nhận tính năng, thời điểm chạy, tiêu chí khớp và nhóm được quyền xử lý trong phiên bản sử dụng.

### 6.5. Phân loại kết quả khớp

| Kết quả xác minh | Hướng xử lý |
|---|---|
| Không có khớp đủ căn cứ | Tiếp tục new hire theo quy trình |
| Khớp một nhân viên đang làm | Kiểm kịch bản nội bộ/chuyển đổi phù hợp; không tạo person khác tùy tiện |
| Khớp một người đã nghỉ | Xác định rehire với employment cũ hoặc mới theo quy tắc |
| Nhiều hồ sơ có khả năng khớp | Giữ bước xác minh, không chọn ngẫu nhiên |
| Trùng tên nhưng là người khác | Ghi bằng chứng phân biệt rồi tiếp tục theo quy trình |
| Dữ liệu chưa đủ để quyết định | Yêu cầu bổ sung tại đúng bước và đúng quyền |
| Hệ đã có hồ sơ từ lần gửi trước | Kiểm xử lý lại cùng quyết định, không coi là tuyển người khác |

Không có quy tắc chung “trùng email thì gộp” hoặc “khác email thì tạo mới”. Email có thể đổi; dữ liệu nhập có thể sai; người dùng có thể chưa có email công ty ở giai đoạn onboarding.

### 6.6. Quyền ảnh hưởng đến kiểm trùng

Người dùng không thấy hồ sơ trong tìm kiếm chưa chứng minh hồ sơ không tồn tại. Cần phân biệt không có dữ liệu với không có quyền xem hoặc dữ liệu không nằm trong phạm vi công cụ tìm.

Bộ kiểm thử nên có người đúng quyền và người ngoài phạm vi. Người ngoài phạm vi không được đọc hồ sơ nhạy cảm; quy trình vẫn phải có đường xử lý để tránh tạo người trùng do bỏ qua kiểm tra.

Không giải quyết bằng cách cấp quyền xem toàn bộ nhân viên cho mọi recruiter. Phân quyền cần theo vai trò và nhiệm vụ; trường hợp nghi ngờ khớp được chuyển đến người có thẩm quyền phù hợp.

## 7. Tạo hồ sơ hire và xác nhận kết quả

### 7.1. Kiểm dữ liệu ở bước hire

Đối chiếu tối thiểu theo phạm vi được cấu hình:

| Nhóm dữ liệu | Điều cần kiểm |
|---|---|
| Con người | Đúng người, không liên hệ nhầm hồ sơ tồn tại |
| Quan hệ việc làm | Đúng loại kịch bản, ngày bắt đầu và pháp nhân |
| Thông tin công việc | Đơn vị, job/position nếu áp dụng, manager và cost center |
| Thông tin cá nhân | Đúng giá trị đã rà soát, đúng trường và phạm vi |
| Dữ liệu đầu vào thù lao | Đúng khoản, số tiền, currency, frequency và hiệu lực |
| Workflow | Các bước bắt buộc đã hoàn tất hoặc còn chờ có chủ đích |
| Định danh | Khóa đã cấp và quan hệ với nguồn |
| Lịch sử | Người thực hiện, thời điểm, tham chiếu quyết định |

Không điền giá trị mặc định không có căn cứ để vượt kiểm tra trường bắt buộc. Với một mã cost center chưa có, cần sửa dữ liệu tham chiếu và xử lý lại luồng; không tự chọn cost center gần giống.

### 7.2. Manage Pending Hires và Automatic Hire

Manage Pending Hires được dùng để xử lý các hồ sơ chờ hire. Tài liệu SAP nêu các trường hợp cần can thiệp khi automatic hire chưa hoàn tất do workflow, dữ liệu thiếu/không hợp lệ hoặc duplicate user. Một dòng còn trong danh sách phải được kiểm nguyên nhân, không xem như hồ sơ nhân viên đã hoàn tất. [SAP Help — Using Manage Pending Hires Tool](https://help.sap.com/docs/successfactors-employee-central/implementing-employee-central-core/using-manage-pending-hires-tool?ai=true)

Automatic Hire là chức năng phải được thiết lập và có phạm vi kịch bản hỗ trợ. Không đồng nhất “đã bật tự động” với việc mọi loại rehire hoặc employment đều chạy tự động. Khi lỗi, kiểm mapping và dữ liệu trước khi retrigger. [SAP Help — Automatic Hire](https://help.sap.com/docs/successfactors-recruiting/setting-up-and-maintaining-sap-successfactors-recruiting/automatic-hire)

Nếu triển khai dùng hire thủ công có kiểm soát, tiêu chí không phải “phải tự động”. Tiêu chí là đúng người, đúng dữ liệu, đúng phê duyệt và không tạo trùng theo thiết kế được chọn.

### 7.3. Hire hoàn tất và ngày có hiệu lực

Cần ghi riêng:

- Thời điểm người dùng hoàn tất thao tác hoặc workflow hire.
- Ngày quan hệ việc làm có hiệu lực.
- Trạng thái người dùng ở thời điểm quan sát.
- Trạng thái nhận dữ liệu của hệ tiếp theo.

Một hire tương lai có thể đã được chuẩn bị trước ngày đi làm. Không tự tính người đó là active headcount hôm nay chỉ vì thao tác hire đã được hoàn tất.

Không lấy ngày application chuyển vào một trạng thái Recruiting làm ngày vào làm nếu hai trường có ý nghĩa khác nhau. Ngày tuyển dụng dùng cho chỉ số quá trình cần được phân biệt với ngày hiệu lực employment.

### 7.4. Nếu hồ sơ tiếp tục sang SAP HCM

Khi EC là nguồn và dữ liệu được sao chép sang hệ SAP HCM, kiểm quan hệ employment–khóa nhân viên đích cùng các khoảng ngày. Tài liệu SAP mô tả một employment mới dẫn đến personnel number mới trong tích hợp được nêu; không suy rằng mọi dòng Job Information tạo một personnel number mới. [SAP Help — How Replication of Employments Results in Personnel Numbers](https://help.sap.com/docs/successfactors-employee-central-integration-to-business-suite/replicating-employee-master-data-and-organizational-assignments-from-employee-central-to-sap-erp-hcm/how-replication-of-employments-from-employee-central-results-in-personnel-numbers-in-sap-erp-hcm?state=PRODUCTION)

Nếu hire chính thức tại SAP HCM, kiểm action, dữ liệu chủ và khóa theo quy trình HCM đã cấu hình. Không yêu cầu phải có một employee EC đầy đủ nếu kiến trúc thực tế không dùng EC làm hệ hire.

## 8. Gửi lại cùng quyết định mà không tạo trùng

### 8.1. Quyết định nghiệp vụ khác lần truyền

Một quyết định hire có thể được truyền nhiều lần vì retry, nhận lại file, thông báo bị lặp hoặc người vận hành gửi bù. Mỗi lần truyền có thể có một Message ID mới. Điều đó không làm phát sinh một quyết định tuyển mới.

Trong HR-07, yêu cầu đã cho là nhập lại **TD-07** hoặc **DC-07** với cùng mã và nội dung vẫn chỉ có một nhân viên. Đây là tiêu chí nghiệm thu của ca, không phải tuyên bố mọi giao diện SAP tự bảo đảm nếu chưa cấu hình.

Cần đặc tả:

| Thành phần | Cần xác định |
|---|---|
| Khóa nghiệp vụ | Quyết định/sự kiện nào đang được xử lý |
| Phạm vi khóa | Công ty, loại sự kiện và nguồn nếu cần phân biệt |
| Phiên bản/nội dung | Cùng quyết định cùng dữ liệu hay có sửa đổi |
| Kết quả đã có | Người, employment, phân công hoặc yêu cầu đã được tạo |
| Trạng thái | Chưa xử lý, đang xử lý, lỗi, hoàn tất hoặc cần xác minh |
| Cách xử lý lại | Dùng kết quả đã tồn tại hoặc cập nhật đúng đối tượng theo luồng hỗ trợ |

Một khóa quyết định chỉ cần thiết trong thiết kế nơi có sử dụng nó; không khẳng định SAP có sẵn một trường tên TD-07. Người triển khai phải ánh xạ tham chiếu này vào cơ chế được hỗ trợ của giao diện và quy trình thực tế.

### 8.2. Hành vi mong đợi theo loại yêu cầu

| Yêu cầu đến | Hành vi cần kiểm chứng |
|---|---|
| Chưa từng xử lý, đủ điều kiện | Tạo/cập nhật đúng kết quả một lần |
| Cùng khóa, cùng nội dung, đã hoàn tất | Nhận diện đã xử lý; không tạo thêm hồ sơ |
| Cùng khóa, lần trước lỗi trước khi có kết quả | Cho xử lý lại có kiểm soát sau sửa nguyên nhân |
| Cùng khóa, đã tạo một phần | Xác định phần đã có, hoàn tất đúng chuỗi; không lặp phần tạo mới |
| Cùng khóa nhưng nội dung khác | Không âm thầm coi là bản lặp giống hệt; chuyển quy trình sửa đổi/xử lý xung đột |
| Khóa khác nhưng dữ liệu chỉ cùng một người | Kiểm khớp người và kịch bản, không chỉ kiểm khóa quyết định |
| Hai người cùng xử lý đồng thời | Kiểm soát cạnh tranh; sau cùng không tạo hai kết quả trái thiết kế |

Các hàng này là yêu cầu thiết kế và kiểm thử. Cách triển khai có thể dựa vào chức năng chuẩn, mapping và thành phần tích hợp phù hợp; không cần và không nên sửa trực tiếp bảng nhân sự.

### 8.3. Mã giả để hiểu yêu cầu

~~~text
Khi nhận một quyết định:
    tìm tham chiếu xử lý theo khóa nghiệp vụ và phiên bản

    nếu đã hoàn tất cùng nội dung:
        trả về kết quả đã liên hệ, không tạo thêm người

    nếu nội dung xung đột hoặc chưa xác định được người:
        giữ xử lý và chuyển người có thẩm quyền xác minh

    nếu đang lỗi hoặc mới có một phần:
        kiểm tra kết quả đích trước khi chạy lại

    khi đủ điều kiện:
        thực hiện hành động được hỗ trợ
        ghi liên hệ khóa nguồn–đích
        kiểm dữ liệu và kết quả nghiệp vụ
~~~

Mã giả không phải mã thực thi hoặc giao dịch SAP. Nó giúp chỉ ra rằng “retry” phải hiểu trạng thái đã có, thay vì gọi lại bước create từ đầu mỗi lần.

### 8.4. Không nhầm unique constraint với nhận diện con người

Hai tác vụ cùng tạo hồ sơ có thể cấp hai ID khác nhau và đều vượt kiểm tra ID chưa dùng. Vì vậy cần thử song song khi quy trình có nhiều người hoặc nhiều nguồn tạo hire.

Một kiểm soát tốt cũng phải nhận ra trường hợp chỉ trùng tên nhưng là hai người khác nhau. Mục tiêu là tránh tạo thừa người **và** tránh nối nhầm người. Không đánh đổi một lỗi bằng cách gộp tất cả bản ghi có tên tương tự.

## 9. Phát hiện và xử lý lỗi ở đúng điểm bàn giao

### 9.1. Lập nhật ký có thể truy vết

Một bản ghi lỗi cần có:

~~~text
Tham chiếu nghiệp vụ:
Khóa candidate/application nếu thuộc luồng:
Khóa person/employment nếu đã có:
Quyết định và phiên bản:
Hệ nguồn / hệ nhận:
Thời điểm và múi giờ:
Message/request/correlation ID:
Trạng thái từng lớp:
Trường hoặc danh mục liên quan:
Kết quả đã tồn tại ở đích:
Người chịu trách nhiệm sửa:
Điều kiện xử lý lại:
Kết quả đối chiếu sau xử lý:
~~~

Không cần chép toàn bộ dữ liệu cá nhân vào nhật ký. Dùng dữ liệu giả và các trường đủ giải thích lỗi trong môi trường học tập.

### 9.2. Biên nhận không đồng nghĩa ghi nhận nghiệp vụ hoàn tất

Đường truyền có thể tiếp nhận thông điệp nhưng yêu cầu tổ chức hoặc hồ sơ đích còn lỗi. SAP mô tả các trạng thái Open, Pending, Failed, Successful và Outdated cho organizational assignment replication trong tích hợp cụ thể. Phải đọc trạng thái đúng lớp, không áp các tên này cho mọi giao diện. [SAP Help — Processing and Statuses of Replication Requests](https://help.sap.com/docs/SAP_SUCCESSFACTORS_EMPLOYEE_CENTRAL_INTEGRATION_TO_SAP_BUSINESS_SUITE/a7f164924edd4dfe817b7bdc2fc4927a/processing-and-statuses-of-replication-requests?locale=en-US&state=PRODUCTION&version=latest)

Một tiêu chí hoàn tất nên yêu cầu:

1. Nguồn có dữ liệu đã được duyệt.
2. Giá trị trên đường bàn giao có ý nghĩa đúng.
3. Đích đã chấp nhận và ghi đúng đối tượng.
4. Các quan hệ phụ thuộc cần thiết đã có.
5. Kiểm lại không thấy person/employment/phân công thừa.
6. Các bước tiếp theo được bỏ chặn đúng thẩm quyền.

### 9.3. Sửa nguyên nhân, không tạo “hồ sơ thay thế”

| Lỗi | Cách khoanh vùng |
|---|---|
| Thiếu trường bắt buộc | Xem nguồn, data model và mapping |
| Sai mã danh mục | Kiểm external code, mapping, tồn tại và hiệu lực ở đích |
| Người quản lý chưa có ở đích | Kiểm thứ tự/phụ thuộc và trạng thái người quản lý |
| Duplicate user | Xác minh khóa đã cấp và kết quả từ lần trước |
| Có người có khả năng khớp | Chuyển đúng người xác minh; không đổi tên để né kiểm tra |
| Workflow còn chờ | Xử lý bước nghiệp vụ còn chờ, không tạo yêu cầu khác |
| Retry làm tăng số hồ sơ | Dừng nhân bản, xác định nguồn lặp và liên hệ xử lý |
| Hệ nguồn đúng, đích sai | Tách lỗi biến đổi/truyền/áp dụng khỏi lỗi dữ liệu gốc |

Không tự xóa một hồ sơ có thể đã liên hệ bảng công, payroll hoặc kế toán để “làm lại cho sạch”. Cần dùng quy trình được hỗ trợ và xác định ảnh hưởng của các kết quả đã phát sinh.


## 10. Áp dụng ca HR-07: một nhân viên, hai phân công

### 10.1. Dữ kiện được sử dụng trong bài

Công ty giả lập **NS01**, giờ Việt Nam, tiền VND. NV-07 vào làm ngày **01/07/2026** theo quyết định **TD-07**, mã đăng nhập **U-07**. Đơn vị A dùng **CC-A**, đơn vị B dùng **CC-B**, cùng thuộc NS01.

Quyết định **DC-07** được duyệt ngày **13/07/2026**, có hiệu lực từ **00:00 ngày 16/07/2026**. Hai khoảng phân công không được hở hoặc chồng lên nhau:

| Khóa hồ sơ phân công | Từ ngày | Đến hết ngày | Đơn vị | Trung tâm chi phí | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07/2026 | 15/07/2026 | A | CC-A | QL-A |
| NV-07/B | 16/07/2026 | 31/08/2026 | B | CC-B | QL-B |

Ca quy định nhập lại TD-07 hoặc DC-07 cùng mã và nội dung vẫn chỉ có **một nhân viên**. Không tạo NV-07 thứ hai, không biến hai phân công thành hai người và không tạo thêm tài khoản để giải quyết lỗi quyền.

### 10.2. Giới hạn bằng chứng tuyển dụng trong HR-07

Dữ kiện HR-07 bắt đầu từ quyết định TD-07 và ngày vào làm. Ca **không cung cấp** mã requisition, candidate, application, offer, onboarding process hoặc lịch phê duyệt tương ứng của các bước đó.

Vì vậy:

| Nội dung | Có thể dùng từ dữ kiện | Chưa được phép khẳng định |
|---|---|---|
| Quyết định tuyển và nhân viên | TD-07 → NV-07, hire 01/07/2026 | Một requisition/offer cụ thể đã duyệt trên SAP |
| Tài khoản | U-07 liên quan NV-07 theo ca | Tên kỹ thuật của person/user key trong từng API |
| Điều chuyển | DC-07, duyệt 13/07, hiệu lực 16/07 | DC-07 là một đợt tuyển người mới |
| Onboarding | Dùng phương pháp kiểm chứng chung của bài | Có một onboarding process mang mã tự đặt trong ca |
| Payroll và chi phí | Có dữ kiện để kiểm hệ quả phân công | Toàn bộ tuyển dụng đã PASS chỉ vì lương đúng |

Khi thực hành end-to-end trên một môi trường, cần gắn các chứng cứ tuyển dụng thật của **môi trường giả lập đó** vào TD-07. Nếu chưa có, ghi “chưa có bằng chứng đầu nguồn” ở những bước tương ứng. Không tự tạo mã requisition/offer trong bài rồi trình bày như dữ kiện đã được cung cấp.

Đây là giới hạn chứng cứ của ca, không cản việc học và kiểm các yêu cầu định danh, phân công, lỗi mapping và đối chiếu được nêu rõ.

### 10.3. Bảng liên hệ nguồn–đích cần hoàn thiện khi thực hành

| Tham chiếu | Quan hệ cần chứng minh |
|---|---|
| TD-07 | Quyết định tuyển của đúng NV-07 |
| NV-07 | Một định danh nhân viên trong ca |
| U-07 | Mã đăng nhập của NV-07, không thay khóa mọi hệ |
| NV-07/A | Phân công A của cùng NV-07 đến hết 15/07 |
| DC-07 | Quyết định thay đổi phân công, không tạo người mới |
| NV-07/B | Phân công B của cùng NV-07 từ 16/07 |
| Khóa thực tế tại hệ nhận | Liên hệ đúng NV-07 theo thiết kế được giao |
| MAP-07 | Ngoại lệ nhận DC-07 khi đích thiếu CC-B |

Các cột khóa kỹ thuật chưa được đề cung cấp phải được đọc từ môi trường và ghi vào bằng chứng khi thực hành. Không đoán PERNR hoặc person-id-external của NV-07.

### 10.4. Kiểm ngày biên

| Thời điểm kiểm | Phân công phải áp dụng theo ca |
|---|---|
| 01/07/2026 | A, CC-A, QL-A |
| 15/07/2026 | A, CC-A, QL-A |
| Trước 00:00 ngày 16/07 | Vẫn theo khoảng A |
| Từ 00:00 ngày 16/07 | B, CC-B, QL-B |
| 31/07/2026 | B, CC-B, QL-B |
| 31/08/2026 | B trong khoảng được cung cấp |

Ngày duyệt 13/07 không làm B có hiệu lực từ 13/07. Ngày truyền lại DC-07 cũng không thay ngày hiệu lực 16/07. Phải phân biệt ngày ghi nhận và thời điểm áp dụng nghiệp vụ.

Nếu hệ lưu khoảng ngày với “đến hết ngày”, A kết thúc 15/07 và B bắt đầu 16/07 là liên tiếp. Nếu công cụ kỹ thuật dùng khoảng có đầu cuối loại trừ, phải quy đổi tương đương và chứng minh không hở/chồng. Không đưa một quy tắc cộng trừ ngày mù quáng vào mọi API.

### 10.5. Kiểm nhập lại TD-07

Thực hiện trong môi trường hoặc bản sao được giao:

1. Đối chiếu dữ kiện TD-07 và hồ sơ NV-07 đã tạo.
2. Ghi số lượng người, các khóa liên hệ và phân công hiện có.
3. Nhập/gửi lại TD-07 cùng mã và cùng nội dung bằng đường được hỗ trợ.
4. Kiểm phản hồi và đối tượng được liên hệ.
5. Đếm lại người, user theo thiết kế và bản ghi liên quan.
6. Kiểm không bị khởi tạo lại một chuỗi hire có khả năng tạo thêm hồ sơ.

Kết quả mong đợi: **vẫn một nhân viên NV-07**. Nếu hệ hiển thị “đã xử lý” hoặc phản hồi tương đương, cần xác minh hồ sơ đích; nếu phản hồi thành công mà có thêm người thì ca không đạt.

Không yêu cầu phải có một nhãn thông báo cụ thể vì ca chưa chỉ định sản phẩm/giao diện. Hành vi nghiệp vụ là điều cần kiểm chứng.

### 10.6. Kiểm nhập lại DC-07

Sau khi DC-07 được áp dụng đúng, nhập/gửi lại cùng mã và nội dung. Kết quả mong đợi:

- Vẫn một nhân viên.
- Hai phân công liên tiếp theo đúng dữ kiện.
- Không có bản ghi B thứ hai cùng khoảng ngày.
- Không kéo dài A chồng lên B.
- Không thay ngày hiệu lực thành ngày chạy lại.
- Không tạo một quyết định tuyển mới hoặc employment ngoài yêu cầu.

Đếm hai dòng phân công là đúng trong ca. Đếm hai người là sai. Nếu báo cáo nối nhân viên với toàn bộ lịch sử rồi đếm dòng, phải sửa phép đếm theo định danh người và điều kiện ngày; không xóa lịch sử B hoặc A để làm tổng giảm về một.

## 11. Nhánh lỗi MAP-07: thiếu CC-B tại hệ nhận

### 11.1. Tái hiện đúng lỗi đã cho

Trong nhánh lỗi, hệ thống đích chưa có CC-B khi nhận DC-07. Phải ghi ngoại lệ **MAP-07**, chặn chốt lương cho hồ sơ này và không tự gán toàn bộ tháng về CC-A.

Các dữ kiện phải giữ nguyên:

| Nội dung | Giá trị không được thay để né lỗi |
|---|---|
| Nhân viên | NV-07 |
| Tài khoản | U-07 |
| Quyết định thay đổi | DC-07 |
| Ngày duyệt | 13/07/2026 |
| Ngày có hiệu lực B | 16/07/2026 |
| Cost center đích theo quyết định | CC-B |
| Số người | Một người |
| Khoảng A | Đến hết 15/07/2026 |

Không thay CC-B bằng CC-A, không tạo nhân viên khác thuộc B và không cấp thêm một tài khoản để “đi đường khác”. Những cách này làm sai quyết định hoặc định danh, dù có thể khiến một bước kỹ thuật đi tiếp.

### 11.2. Bằng chứng trước khi xử lý lại

Ghi tại MAP-07:

- Tham chiếu DC-07 và NV-07.
- Thời điểm hệ đích nhận, theo giờ Việt Nam hoặc có quy đổi rõ.
- Thông báo lỗi cho thấy CC-B chưa có/không được xác định.
- Dữ liệu nguồn vẫn giữ đúng CC-B và ngày hiệu lực.
- Phần dữ liệu đã có ở đích, nếu có, cùng các khoảng ngày.
- Trạng thái chặn chốt lương của NV-07.
- Người nhận trách nhiệm đồng bộ danh mục và người theo dõi xử lý lại.

Nếu chỉ có thông điệp lỗi mà chưa kiểm hồ sơ đích, chưa đủ cơ sở chạy lại toàn bộ bước create. Có thể nguồn hoặc một phần đích đã có kết quả; phải nhận diện phần đó trước.

### 11.3. Chuỗi khắc phục và điều kiện bỏ chặn

Theo ca:

~~~text
Xác nhận MAP-07 và chặn chốt
    → đồng bộ CC-B
    → kiểm mã/hiệu lực/phạm vi CC-B ở đích
    → gửi bù DC-07
    → chạy lại theo cơ chế được hỗ trợ
    → đối chiếu hai khoảng ngày của cùng NV-07
    → HR và kế toán ký xác nhận
    → chỉ khi đủ điều kiện mới bỏ chặn
~~~

Không bỏ chặn chỉ vì thông điệp gửi bù đã được tiếp nhận. Phải thấy đúng dữ liệu đích, không trùng hồ sơ và đủ chữ ký theo ca. Người ghi nhận thử nghiệm cần ghi rõ ai ký, khi nào và nội dung đã xác nhận.

### 11.4. Các phép kiểm sau xử lý

| Phép kiểm | Kết quả mong đợi |
|---|---|
| Số nhân viên NV-07 | 1 |
| Phân công A | 01/07–15/07, A, CC-A, QL-A |
| Phân công B | 16/07–31/08, B, CC-B, QL-B |
| Hở/chồng khoảng | Không có |
| Bản ghi B sinh thêm do retry | Không có |
| Quyết định nguồn | Vẫn DC-07 đúng nội dung |
| Trạng thái ngoại lệ | Có dấu vết xử lý và đối chiếu lại |
| Bỏ chặn | Chỉ sau xác nhận HR và kế toán |

Kết quả mong đợi không đồng nghĩa đã quan sát. Trong báo cáo thực hành phải có cột kết quả thực tế và bằng chứng, không đánh PASS trước khi chạy.

## 12. Dùng bảng công và chi phí làm bằng chứng hậu kiểm

### 12.1. Phạm vi số liệu cần dùng

Bài không tính lại toàn bộ quy trình payroll của HR-07. Chỉ dùng các số liệu cần thiết để chứng minh phân công sau hire/điều chuyển đi đến đúng trung tâm chi phí.

Dữ liệu đầu vào đã duyệt lúc **18:00 ngày 31/07/2026**:

| Bảng công | Trung tâm | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp | Chi phí |
|---|---|---:|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 | 4.400.000 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 | 5.300.000 |
| **Tổng** | | **176** | **8** | **4** | **200.000** | **9.700.000** |

Lịch giả lập thứ Hai–thứ Sáu, 8 giờ/ngày. Tổng giờ theo lịch là **184**, gồm 176 giờ thực làm trong ca và 8 giờ phép có lương. Giờ thêm nằm ngoài giờ thường, không cộng 4 giờ thêm vào để thay tổng lịch 184.

Giờ thường và phép có lương cùng giá 50.000 đồng/giờ. Giờ thêm đã duyệt trả trọn 75.000 đồng/giờ. Ngày 09/07 nghỉ phép 8 giờ; số dư đầu 16 giờ, cuối 8 giờ. Bốn giờ thêm B diễn ra 21/07; phụ cấp một lần 200.000 đồng tính cho B. Không có phụ cấp khác trong ca.

### 12.2. Đối chiếu trách nhiệm từ phân công đến chi phí

~~~text
CC-A:
(80 giờ thường + 8 giờ phép) × 50.000
= 4.400.000

CC-B:
96 × 50.000 + 4 × 75.000 + 200.000
= 4.800.000 + 300.000 + 200.000
= 5.300.000

Tổng tháng 7 theo L-07:
4.400.000 + 5.300.000 = 9.700.000
~~~

Hai chứng từ chi phí theo đề:

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 31/07/2026 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07/2026 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |

Cầu nối cần chứng minh:

~~~text
TD-07 → một NV-07
DC-07 → hai khoảng phân công đúng ngày
Khoảng A → TS-A → chi phí CC-A → JL-07-A
Khoảng B → TS-B → chi phí CC-B → JL-07-B
~~~

Nếu tổng 9.700.000 đúng nhưng toàn bộ vào CC-A, ca vẫn không đạt. Tổng đúng không bù cho sai trách nhiệm chi phí. Nếu có hai người NV-07/A và NV-07/B ngoài ý muốn, đúng hai khoản chi phí cũng chưa chứng minh mô hình định danh đúng.

### 12.3. Không dùng tiền thực trả thay chi phí để chứng minh hire

HR-07 có tạm ứng ADV-07 1.000.000 ngày 10/07, cấn trừ OFF-07 ngày 31/07 và số phải trả còn 8.700.000. Tệp CHI-07 có một dòng NV-07; chỉ đối chiếu tất toán khi có BK-07 ngày 03/08.

Các số này giúp kiểm không nhân đôi người nhận hoặc khoản chi. Tuy nhiên:

- Một dòng trong CHI-07 chưa chứng minh chỉ có một person trong toàn bộ hệ HR.
- Biên nhận file không chứng minh tiền đã được ghi nhận thanh toán.
- Số trả 8.700.000 khác chi phí 9.700.000 do cấn trừ tạm ứng theo đề.
- Không trừ thêm tạm ứng vào chi phí để làm hai số bằng nhau.

Ở bài này, giữ chúng như hậu kiểm liên hệ định danh và nguồn dữ liệu. Bằng chứng tuyển dụng ban đầu vẫn cần được xác nhận tại những bước tương ứng.

### 12.4. Hồi tố không tạo hire lần thứ hai

Ngày 05/08, QL-A xác nhận OT-07 bị bỏ sót: **2 giờ thêm ngày 14/07**. HR duyệt bổ sung ngày 06/08 qua quy trình hồi tố, không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A.

Theo dữ kiện:

~~~text
Chênh lệch = 2 × 75.000 = 150.000 đồng
Ngày làm việc gốc = 14/07 → thuộc A/CC-A
~~~

Giữ nguyên L-07 đã khóa. RET-07 chỉ ghi chênh lệch 150.000 trong tháng 8 về CC-A; phương án chuyển sang CC-B bị bác. JL-RET-07 ngày 06/08 ghi chi phí CC-A, và BK-RET-07 ngày 07/08 ghi thanh toán 150.000.

Điểm liên quan đến bài là **NV-07 vẫn là cùng một nhân viên**. RET-07 không phải quyết định tuyển mới; OT-07 không tạo person/employment mới. Phát lại OT-07 hoặc BK-RET-07 không sinh thêm bảng, chi phí hoặc khoản chi thứ hai theo ca.

Khi đối chiếu lịch sử, ngày làm việc gốc quyết định lát cắt phân công của khoản này. Đơn vị hiện tại B không xóa quan hệ lịch sử A.

### 12.5. Hai góc nhìn chi phí giữ nguyên một người

Sau hồi tố, theo phạm vi chứng từ của đề:

| Góc nhìn | CC-A hoặc tháng 7 | CC-B hoặc tháng 8 | Tổng |
|---|---:|---:|---:|
| Theo tháng làm việc, phân bổ trung tâm | CC-A: 4.550.000 | CC-B: 5.300.000 | 9.850.000 |
| Theo kỳ ghi sổ | Tháng 7: 9.700.000 | Tháng 8: 150.000 | 9.850.000 |

Hai hàng có hai cách nhóm, không phải các khoản để cộng tiếp với nhau. Chỉ xét các chứng từ trong đề, không thêm payroll thường kỳ tháng 8.

Tổng hai tệp lương là 8.850.000; cộng tạm ứng đã chi 1.000.000 thì tiền ra là 9.850.000. Sau 07/08, tạm ứng và lương phải trả đều bằng 0 theo dữ kiện. Những phép kiểm này bảo toàn số tiền trong chuỗi, nhưng không cho phép suy thêm dữ liệu tuyển dụng chưa có.

## 13. Quyền truy cập cũng phải giữ đúng định danh

### 13.1. Không giải quyết điều chuyển bằng nhân bản tài khoản

Theo HR-07:

| Mốc thử | Quyền được giữ | Kết quả phải từ chối |
|---|---|---|
| 15/07 | U-07 nhập yêu cầu công việc cho A | Ghi cho B, tự duyệt công hoặc xem lương người khác |
| 16/07 | U-07 nhập yêu cầu cho B; QL-B duyệt công B | U-07 ghi cho A; QL-A sửa hồ sơ hiện tại của NV-07 |
| 06/08 | Nhóm lương đọc OT-07 đã duyệt để hồi tố | Sửa trực tiếp L-07 hoặc tự duyệt tệp chi |

Định danh nhân viên và quyền giao dịch phải được kiểm trên từng ứng dụng theo phạm vi cấu hình thực tế. Không suy quyền ghi nghiệp vụ chỉ từ quyền xem hồ sơ HR.

Khi U-07 không làm được giao dịch cho B, không tạo một “U-07-B” để né lỗi. Phải tìm nguồn cấp quyền, phạm vi tổ chức và điều kiện hiệu lực trong luồng được giao.

### 13.2. Nhánh Fiori riêng trong ca

Trong nhánh Fiori, U-07 vẫn thấy ứng dụng nhưng thao tác cho B bị từ chối lúc **08:10 ngày 16/07**. INC-07 cho thấy vai trò mới thiếu phạm vi B. Sau khi được duyệt và chỉnh đúng phạm vi, thử lại **09:00 bằng phiên mới**:

- Yêu cầu cho B thành công.
- Yêu cầu cho A vẫn bị từ chối.

Đính kèm cả hai kết quả trước khi kết luận đã xử lý. Đây là lỗi phạm vi quyền trong nhánh riêng, không phải bằng chứng cần tạo lại nhân viên hay khởi động lại toàn bộ tuyển dụng.

### 13.3. Nhánh kết thúc hợp đồng trên bản sao

TV-07 có hiệu lực từ **00:00 ngày 01/09** và được thử riêng trên bản sao, không tính thêm lương. U-07 không được đăng nhập hoặc giao dịch sau khi nghỉ; chỉ người có quyền lưu trữ tra lịch sử trong phạm vi.

Không xóa người chỉ để làm số active giảm. Hồ sơ lịch sử cần được quản lý theo quy trình. Việc chặn đăng nhập và việc trạng thái nhân sự có hiệu lực là những kết quả phải được kiểm riêng.

## 14. Kiểm số người qua ngày điều chuyển

### 14.1. Dữ liệu nền và kết quả mong đợi

Thêm 9 nhân viên nền ở A và 7 ở B không thay đổi. Họ chỉ tham gia phép đếm, không nằm trong bảng lương thử.

| Mốc | Người tại A | Người tại B | Tổng người khác nhau |
|---|---:|---:|---:|
| 15/07 | 10 | 7 | 17 |
| 16/07 | 9 | 8 | 17 |
| 31/07 | 9 | 8 | 17 |
| Sau TV-07 có hiệu lực trong nhánh kết thúc | Theo phạm vi nhánh | Theo phạm vi nhánh | 16 |

NV-07 chuyển từ A sang B, nên tổng toàn công ty không tăng. Hai bản ghi phân công được nhìn theo lịch sử không được cộng thành hai nhân viên tại cùng thời điểm.

### 14.2. Phép đếm cần hai điều kiện

~~~text
Chọn đúng ngày báo cáo
    → chọn phân công có hiệu lực tại ngày đó
    → đếm người theo định danh người phù hợp
    → phân nhóm đơn vị trong cùng phạm vi
~~~

Không chỉ dùng DISTINCT một cách máy móc sau khi nối sai dữ liệu. Nếu một người bị gắn hai đơn vị cùng ngày do khoảng chồng, phép đếm distinct toàn công ty có thể vẫn là 17 nhưng tổng A+B thành 18. Cần kiểm cả tính duy nhất của phân công theo ca và tổng từng đơn vị.

Ở ca này, chỉ có một phân công áp dụng cho NV-07 tại mỗi mốc. Các mô hình đồng thời nhiều employment hoặc nhiều phân công hợp lệ ở doanh nghiệp khác cần định nghĩa khác; không đưa những mô hình đó vào HR-07 khi đề không nêu.

### 14.3. Dùng đúng tài khoản báo cáo

Theo ca:

| Tài khoản | Phạm vi được thấy | Không được thấy |
|---|---|---|
| BI-A | Số người tổng hợp của A | Lương cá nhân qua drilldown hoặc xuất file |
| BI-AB | Số người tổng hợp của cả A và B | Lương cá nhân qua drilldown hoặc xuất file |
| BI-0 | Không thấy dữ liệu | Dữ liệu nhân sự ngoài quyền |

Một báo cáo chạy bằng BI-A chỉ thể hiện A không phải lỗi thiếu toàn công ty. Phải dùng BI-AB để kiểm tổng 17 và phân bố cả hai đơn vị. Không cấp thêm quyền nhạy cảm chỉ để tiện chụp một bảng kiểm.

## 15. Bài thực hành HR-07

### 15.1. Đề bài

Dùng đúng các dữ kiện HR-07 ở phần 10–14. Không tự thêm application, offer hoặc ID kỹ thuật. Trả lời trước khi xem phần tự đối chiếu:

1. Trong HR-07 có bao nhiêu nhân viên NV-07 và bao nhiêu bản ghi phân công được yêu cầu?
2. Sau nhập lại TD-07 cùng mã/nội dung, số người phải thay đổi thế nào?
3. Ngày 13/07, 15/07 và 16/07 áp dụng đơn vị/trung tâm nào? Vì sao ngày duyệt không thay ngày hiệu lực?
4. Nếu nhận DC-07 khi chưa có CC-B, cần ghi ngoại lệ nào, chặn điều gì và không được dùng giải pháp tạm nào?
5. Sau đồng bộ CC-B và gửi bù DC-07, cần kiểm gì trước khi bỏ chặn?
6. Theo phép đếm có 9 người nền A và 7 người nền B, tính số người ngày 15/07 và 16/07. Nếu báo cáo cho tổng 18 từ 16/07, cần kiểm gì?
7. Có thể kết luận toàn bộ offer và Onboarding của NV-07 đã được kiểm chứng từ TD-07 và chi phí L-07 không?
8. Truy từ hai phân công đến TS-A, TS-B và JL-07-A/B; tính lại chi phí từng trung tâm.
9. Vì sao OT-07 được trả bổ sung trong tháng 8 vẫn thuộc CC-A và không tạo hire mới?
10. Nhánh Fiori cho thấy U-07 thấy app nhưng bị từ chối cho B; có nên tạo người hoặc user mới không?
11. Sau khi thử lại cùng TD-07, DC-07 và OT-07, cần những loại bằng chứng nào để chứng minh không trùng?

Nếu thực hành trên hệ thống, thêm kết quả quan sát, tài khoản thử, thời gian và tham chiếu bằng chứng. Nếu chưa chạy, ghi “chưa thực hiện”, không đánh PASS bằng đáp án lý thuyết.

### 15.2. Phần tự đối chiếu

**Câu 1:** Một nhân viên NV-07, hai bản ghi phân công NV-07/A và NV-07/B. Hai khóa phân công không phải hai định danh người.

**Câu 2:** Không tăng. Phải liên hệ kết quả đã có của TD-07 và giữ một nhân viên. Số lần truyền có thể tăng trong log nhưng không làm tăng số người.

**Câu 3:** Ngày 13/07 và 15/07 vẫn A/CC-A; từ 00:00 ngày 16/07 là B/CC-B. Ngày duyệt chỉ ghi thời điểm quyết định được chấp thuận; hiệu lực đã được đề xác định riêng.

**Câu 4:** Ghi MAP-07, chặn chốt lương cho NV-07. Không tự gán toàn bộ tháng về CC-A, không đổi ngày hiệu lực và không tạo nhân viên khác để tránh lỗi.

**Câu 5:** Kiểm CC-B tại đích, gửi bù đúng DC-07, hai khoảng ngày không hở/chồng, một người và không có phân công B lặp. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

**Câu 6:** Ngày 15/07: A 10, B 7, tổng 17. Ngày 16/07: A 9, B 8, tổng 17. Tổng 18 cần kiểm tạo trùng người, chồng phân công, phép nối hoặc phép đếm dòng lịch sử. Không tự xóa một dòng bất kỳ để đưa tổng về 17.

**Câu 7:** Không. Ca chưa có requisition, application, offer hoặc onboarding process. Chi phí đúng chỉ hỗ trợ kiểm hệ quả phân công; không thay bằng chứng tuyển dụng đầu nguồn.

**Câu 8:** A là (80 + 8) × 50.000 = 4.400.000; B là 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000. Hai chứng từ JL-07-A và JL-07-B phải bảo toàn đúng các trung tâm, tổng 9.700.000.

**Câu 9:** OT-07 là 2 giờ thêm ngày 14/07, khi NV-07 còn thuộc A. Chênh lệch là 150.000 về CC-A; tháng ghi sổ là tháng 8 theo ca. Giữ nguyên L-07, không tạo employee hoặc employment mới.

**Câu 10:** Không. INC-07 chỉ ra vai trò mới thiếu phạm vi B. Sửa đúng phạm vi sau phê duyệt, thử bằng phiên mới: B thành công, A vẫn bị từ chối. Giữ nguyên định danh.

**Câu 11:** Cần cả log nhận/xử lý, khóa nghiệp vụ và liên hệ nguồn–đích, số người trước/sau, các khoảng phân công, bảng kết quả liên quan và đối chiếu số tiền nếu sự kiện có tác động tiền. Phải kiểm kết quả ở đích, không chỉ đếm số dòng log.

## 16. Bộ kiểm thử end-to-end có thể tái sử dụng

| Mã ca gợi ý | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| HIRE-01 | Requisition đủ phê duyệt, đúng application và offer | Bàn giao đúng phiên bản và người |
| HIRE-02 | Offer chưa đủ điều kiện theo thiết kế | Không đi tiếp trái quy trình |
| HIRE-03 | Hai người trùng tên | Không gộp nhầm |
| HIRE-04 | Người đã tồn tại với dữ liệu khác một phần | Có đường xác minh, không tự tạo mới để né |
| HIRE-05 | Có khớp hồ sơ đã nghỉ | Dùng đúng kịch bản rehire được hỗ trợ |
| HIRE-06 | Hire tương lai | Không đổi ngày hiệu lực thành ngày xử lý |
| HIRE-07 | Gửi lại cùng quyết định | Không tăng person/employment ngoài thiết kế |
| HIRE-08 | Hai người xử lý gần đồng thời | Không tạo hai kết quả trái yêu cầu |
| HIRE-09 | Nguồn đúng, mapping thiếu/sai | Lỗi được xác định đúng lớp và xử lý lại có kiểm soát |
| HIRE-10 | Đích đã có một phần trước lỗi | Không tạo lại phần đã tồn tại |
| HIRE-11 | Cùng mã nhưng nội dung sửa | Nhận diện phiên bản/xung đột, không coi là bản lặp nguyên vẹn |
| HIRE-12 | Điều chuyển sau hire | Cập nhật cùng người, bảo toàn lịch sử và quyền |

Các mã là gợi ý tổ chức bộ test, không phải mã giao dịch SAP và không bổ sung vào dữ kiện HR-07. Chỉ chọn ca phù hợp sản phẩm và phạm vi đã được giao.

Một ca đầy đủ nên có:

~~~text
Kiến trúc và phiên bản:
Luồng hire được chọn:
Vai trò thử:
Điều kiện ban đầu:
Khóa người/quyết định/application liên quan:
Dữ liệu và ngày hiệu lực:
Hành động:
Kết quả mong đợi ở nguồn:
Kết quả mong đợi ở từng điểm bàn giao:
Kết quả mong đợi ở đích:
Kiểm số lượng và liên hệ khóa:
Kết quả thực tế:
Bằng chứng:
Sai lệch và người xử lý:
Kết quả thử lại:
~~~

Không coi một ảnh màn hình có tên nhân viên là bằng chứng đầy đủ. Một ảnh có thể không cho thấy khóa, khoảng ngày, workflow chưa hoàn tất hoặc hồ sơ thứ hai đang tồn tại.

## 17. Tiêu chí nghiệm thu và bàn giao

### 17.1. Tiêu chí theo từng tầng

| Tầng | Cần chứng minh |
|---|---|
| Nhu cầu tuyển | Đúng requisition, phạm vi và phê duyệt theo thiết kế |
| Ứng viên/application | Đúng người và đúng lần ứng tuyển được lựa chọn |
| Offer | Đúng nội dung, phiên bản, phê duyệt và phản hồi cần thiết |
| Onboarding | Đúng luồng, người tham gia, dữ liệu và điều kiện bàn giao |
| Matching | Có kiểm và quyết định về hồ sơ tồn tại theo cơ chế áp dụng |
| Hire | Đúng person/employment, hiệu lực và workflow |
| Tích hợp | Đúng mapping, kết quả đích và quan hệ khóa |
| Gửi lại | Không phát sinh hồ sơ hoặc tác động lặp ngoài yêu cầu |
| Hậu kiểm | Headcount, phân công và kết quả liên quan có thể truy vết |
| Phân quyền | Người dùng thực hiện đúng phạm vi, không né lỗi bằng nhân bản |

Đối với HR-07, không đánh dấu đạt các tầng tuyển dụng chưa có bằng chứng. Có thể nghiệm thu nhánh kiểm định danh, phân công và xử lý MAP-07 theo dữ kiện, trong khi các mục đầu nguồn được ghi là chưa kiểm hoặc cần bổ sung.

### 17.2. Bằng chứng SAP Functional trong HR-07

Hồ sơ bàn giao cần tập trung vào:

- TD-07 liên hệ một NV-07 và U-07 theo phạm vi.
- DC-07 cùng hai khoảng phân công, đúng mốc 16/07.
- Kết quả gửi lại TD-07 và DC-07 không tăng người hoặc phân công thừa.
- MAP-07 trước xử lý, CC-B được đồng bộ, gửi bù và đối chiếu lại.
- Xác nhận HR và kế toán trước bỏ chặn.
- Cầu nối phân công → bảng công → chứng từ chi phí CC-A/CC-B.
- Phép đếm ngày 15/07 và 16/07 bằng đúng tài khoản báo cáo.
- Những giới hạn chưa kiểm, đặc biệt requisition/offer/Onboarding chưa có dữ kiện.

Bằng chứng về cấu hình/tích hợp, quyền vận hành và báo cáo thuộc các nhóm tương ứng trong ca. SAP Functional phải liên hệ chúng để giải thích luồng nghiệp vụ; không tự tuyên bố các nhóm khác đã hoàn tất khi chưa có kết quả.

### 17.3. Những cách kết luận cần tránh

| Kết luận thiếu căn cứ | Cách kết luận có thể kiểm chứng |
|---|---|
| Có mã mới nghĩa là không trùng | Kiểm cả người đã tồn tại, khóa và quan hệ việc làm |
| Trùng tên thì phải gộp | Xác minh đủ dữ liệu và thẩm quyền |
| Offer được duyệt là nhân viên đã được tạo | Kiểm riêng phản hồi, onboarding/hire và hồ sơ đích |
| Onboarding thành công là mọi nhiệm vụ đã xong | Xác định mốc và loại nhiệm vụ của quy trình |
| Một thông điệp thành công là toàn luồng hoàn tất | Kiểm dữ liệu và quan hệ đã ghi tại đích |
| Hai phân công nghĩa là hai nhân viên | Đọc định danh người và hiệu lực |
| Retry phải tạo ID mới để tránh lỗi | Giữ tham chiếu nghiệp vụ, xử lý kết quả đã tồn tại |
| Thiếu CC-B thì dùng CC-A tạm | Trong HR-07 phải MAP-07, chặn chốt và xử lý đúng |
| Không làm được việc cho B thì tạo user mới | Kiểm nguồn cấp quyền và phạm vi của U-07 |
| Lương đúng chứng minh offer đúng | Mỗi tầng cần bằng chứng riêng |

Một kết quả kiểm chứng tốt phải trả lời được: **quyết định nào tạo hoặc thay đổi đối tượng nào, ai được phép thực hiện, giá trị nào đã được duyệt, có hiệu lực khi nào và lần gửi lại đã liên hệ kết quả cũ ra sao**. Với HR-07, điều cốt lõi là một NV-07 đi qua hai phân công đúng ngày, giữ lịch sử và đi đến đúng trách nhiệm chi phí.
