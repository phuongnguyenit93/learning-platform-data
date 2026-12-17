# Kiểm tra phạm vi dữ liệu nhạy cảm và thu hồi quyền khi nhân viên chuyển đơn vị hoặc nghỉ việc

## 1. Mục tiêu và phạm vi bài học

Nhân viên chuyển từ A sang B có thể cần tiếp tục dùng cùng một ứng dụng nhưng chỉ được tạo giao dịch cho B. Quản lý cũ có thể cần xác nhận một khoản công lịch sử nhưng không được sửa hồ sơ hiện tại. Người làm báo cáo có thể được thấy số người của đơn vị mà không được xem lương cá nhân. Ba yêu cầu này không thể giải quyết bằng một lựa chọn chung “có quyền HR”.

Bài thuộc chương **Quyền và đồng bộ HR** của SAP Functional, tập trung xác định phạm vi dữ liệu nhạy cảm và kiểm chứng quyền sau điều chuyển hoặc nghỉ việc. Người học cần nối quyết định nhân sự có hiệu lực với nguồn cấp quyền và kết quả giao dịch trên từng hệ thống.

Sau bài học, người học cần:

- Phân biệt đăng nhập, mở ứng dụng, đọc dữ liệu, sửa dữ liệu, phê duyệt và xuất dữ liệu.
- Mô tả quyền bằng người dùng, thao tác, đối tượng, dữ liệu, thời điểm và kênh truy cập.
- Lần ra tất cả nguồn cấp một quyền trước khi thu hồi.
- Kiểm chứng quyền mới đủ dùng và quyền cũ đã mất sau điều chuyển.
- Kiểm đăng nhập, phiên đang mở và quyền giao dịch sau nghỉ việc theo phương án triển khai.
- Giữ quyền xử lý lịch sử đúng mục đích, không cấp lại quyền quản lý hiện tại.
- Lưu bằng chứng trước/sau mà không làm lộ thêm dữ liệu nhạy cảm.

Ca chính là **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, mã ngữ cảnh **nhan-su-tien-luong**. Công ty NS01, giờ Việt Nam, tiền VND. Dữ liệu và quy tắc chỉ phục vụ kiểm thử; không dùng hồ sơ, tài khoản hoặc thông tin ngân hàng thật. Bài không yêu cầu áp một chính sách pháp luật cụ thể.

Các kết quả trong bài là **mong đợi từ đề**. Chưa có lần thử trên SAP nào được thực hiện thay người học. Khi thực hành, phải ghi riêng kết quả quan sát, tài khoản thử, môi trường, thời gian và bằng chứng.

## 2. Quyền phải được mô tả đủ chiều

### 2.1. Một yêu cầu quyền có thể kiểm chứng

Thay vì ghi “QL-B có quyền NV-07”, dùng cấu trúc:

~~~text
Ai
    được thực hiện thao tác gì
    trên đối tượng/dữ liệu nào
    cho nhóm người hoặc đơn vị nào
    tại thời điểm và trạng thái nào
    qua kênh nào
    theo nguồn cấp và phê duyệt nào?
~~~

Ví dụ trong HR-07: từ 16/07, QL-B được duyệt công phần B theo phạm vi, còn QL-A không được sửa hồ sơ hiện tại của NV-07. Quyền xác nhận OT-07 của ngày 14/07 đi qua quy trình hồi tố, không phải mở lại quyền quản lý hiện tại cho QL-A.

### 2.2. Sáu lớp cần phân biệt

| Lớp | Câu hỏi kiểm chứng | Điều chưa được chứng minh |
|---|---|---|
| Xác thực | Người dùng có đăng nhập được không? | Chưa chứng minh được xem/sửa dữ liệu cụ thể |
| Hiển thị và khởi chạy | Có thấy và mở ứng dụng không? | Chưa chứng minh giao dịch theo đơn vị được phép |
| Chức năng | Có được đọc, tạo, sửa, duyệt hoặc phát hành không? | Chưa xác định đúng tập dữ liệu |
| Phạm vi dữ liệu | Người/đơn vị/trường nào nằm trong quyền? | Chưa chứng minh mọi kênh đều kiểm giống nhau |
| Thời gian | Quyền áp dụng hiện tại, tương lai hay lịch sử? | Chưa chứng minh đã mất quyền tại mốc thay đổi |
| Kênh | UI, báo cáo, drilldown, xuất file, API hoặc ứng dụng khác | Chưa thể suy từ một kênh sang toàn bộ hệ |

Ẩn một nút hoặc tile chỉ là một phần trải nghiệm. Quyết định cho phép thao tác phải được kiểm ở cơ chế nghiệp vụ và dữ liệu tương ứng, không chỉ tại vùng hiển thị.

### 2.3. Phạm vi dữ liệu nhạy cảm trong bài

Để thiết kế kiểm thử, chia theo mục đích sử dụng, không gán mọi trường cùng một quyền:

| Nhóm dữ liệu | Ví dụ | Câu hỏi quyền cần làm rõ |
|---|---|---|
| Tổ chức và công việc | Đơn vị, người quản lý, phân công | Ai xem/sửa, ngày nào có hiệu lực? |
| Thời gian | Giờ công, yêu cầu nghỉ, overtime | Ai nhập, ai duyệt, ai đọc lịch sử? |
| Thù lao và payroll | Mức tiền, kết quả lương, khoản bổ sung | Ai cần xem cá nhân và cho kỳ nào? |
| Thông tin thanh toán | Dữ liệu người nhận, tệp chi | Ai lập, kiểm, duyệt, tải và xem phản hồi? |
| Định danh và liên hệ cá nhân | Mã định danh, địa chỉ, liên hệ | Ai có nhu cầu nghiệp vụ và trường nào cần hạn chế? |
| Báo cáo tổng hợp | Số người theo đơn vị | Có drilldown hoặc export ra chi tiết không? |
| Nhật ký và bằng chứng | Audit, log, ảnh màn hình | Ai được tra, tải và lưu? |

Bảng là phương pháp phân tích phạm vi, không phải định nghĩa pháp lý về từng loại dữ liệu. Khi triển khai, doanh nghiệp phải xác nhận nhóm trường và chính sách tương ứng.

### 2.4. Quyền đọc khác quyền thay đổi

Một người được xem thông tin đơn vị chưa chắc được sửa nó. Quyền xem lịch sử mức lương cũng không tự cho quyền sửa lương hiện tại hoặc import hàng loạt. Tương tự, được tạo yêu cầu công việc không tự cho tự duyệt công.

Kiểm theo từng hành động có ý nghĩa:

~~~text
Đọc hiện tại
Đọc lịch sử
Tạo
Sửa/hiệu chỉnh
Xóa hoặc hủy theo quy trình
Duyệt/từ chối
Import/export
Chia sẻ/chạy báo cáo
Quản trị và cấp quyền
~~~

Không bắt mọi sản phẩm có đúng tám checkbox này. Hãy tìm cơ chế tương đương và thực hiện giao dịch cụ thể để chứng minh yêu cầu.

## 3. Xác định mô hình phân quyền thực tế

### 3.1. SuccessFactors Role-Based Permissions

Trong SuccessFactors, RBP tổ chức quyền qua permission roles, các nhóm người được cấp và target population cho những quyền cần phạm vi người đích. Hai câu hỏi khác nhau là **ai nhận vai trò** và **vai trò đó tác động lên ai**. [SAP Help — Using Role-Based Permissions](https://help.sap.com/doc/2e2b9bb483b4450e8fcbb70e984808e8/2605/en-US/SF_RBP_Adm.pdf#page=5)

Ví dụ khảo sát:

| Thành phần | Câu hỏi |
|---|---|
| Granted/access population | Ai đang được nhận vai trò quản lý A? |
| Permission role | Vai trò cho đọc, sửa hay duyệt trường/chức năng nào? |
| Target population | Vai trò tác động lên những nhân viên nào? |
| Quan hệ | Có dựa vào direct reports hoặc quan hệ quản lý khác không? |
| Tự áp dụng | Có cho tác động lên chính người được cấp không? |
| Kênh sử dụng | Quyền có liên quan UI, báo cáo hoặc API nào? |

Một manager role đúng chức năng nhưng target quá rộng có thể cho QL-A sửa cả người của B. Một target đúng nhưng vai trò chứa quyền xem lương không cần thiết cũng chưa đạt yêu cầu tối thiểu của ca.

### 3.2. Nhóm động và nhóm tĩnh

SAP phân biệt dynamic permission group theo tiêu chí dữ liệu và static group theo thành viên chỉ định. Với nhóm động, khi thuộc tính nhân viên thay đổi, thành viên nhóm có thể được cập nhật theo cơ chế của hệ thống. [SAP Help — Permission Groups](https://help.sap.com/docs/successfactors-platform/implementing-role-based-permissions/permission-groups)

Điều này không cho phép kết luận mọi ứng dụng tự thu hồi quyền cũ chính xác lúc 00:00. Cần kiểm dữ liệu đầu vào, hiệu lực, cập nhật nhóm, job xử lý và quyền có hiệu lực tại từng hệ.

Trong HR-07, cố ý giữ vai trò A trên bản sao có thể qua một nhóm tĩnh hoặc nguồn cấp khác của môi trường. Không tự đặt tên kỹ thuật của nhóm trong đề. Khi tái hiện, ghi đúng nguồn cấp đã dùng để người khác có thể sửa lại đúng nơi.

### 3.3. SAP HCM và các quyền HR trong ABAP

Trong SAP HCM, các kiểm tra quyền có thể dựa trên authorization objects và structural authorization theo cấu hình. SAP nêu P_ORGIN dùng khi đọc/sửa HR infotype, còn P_ORGINCON bổ sung structural profile để kiểm theo ngữ cảnh. [SAP Help — HR Authorizations](https://help.sap.com/docs/HR_RENEWAL/aedd6643e86b4598b779f8e0a5365ba3/4d86877c07791ff4e10000000a42189b.html), [SAP Help — P_ORGINCON](https://help.sap.com/docs/PRODUCT_ID/d3bc4479e3344626be836c03a5c6962f/001f481daa4d46e88bf2d06a0da5ec63.html?locale=en-US&state=PRODUCTION&version=6.18.latest)

Không chọn một object rồi gán mọi trường là dấu * để thử cho nhanh. Cũng không suy cost center CC-A/CC-B chính là trường authorization của mọi ứng dụng. Cần đọc cơ chế kiểm thực sự của giao dịch và mô hình tổ chức được triển khai.

Quyền bắt đầu transaction và quyền dữ liệu là các kiểm tra riêng. Một user vào được chức năng HR chưa chứng minh được đọc mọi infotype hoặc mọi nhân viên.

### 3.4. Fiori: thấy ứng dụng chưa đủ quyền giao dịch

Trong Fiori, catalogs và role assignment cung cấp nội dung khởi chạy; quyền cần cho ứng dụng còn liên quan dịch vụ và backend. SAP mô tả việc tổ chức catalogs cùng các quyền ứng dụng ở front-end/back-end trong PFCG theo phạm vi. [SAP Help — Fiori Content and Authorizations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/22bbe89ef68b4d0e98d05f0d56a7f6c8/99bd67fe11234e4e8b7eed52faa242e2.html)

Vì vậy U-07 thấy app nhưng ghi cho B bị từ chối không phải mâu thuẫn. Cần phân biệt thiếu quyền khởi chạy, thiếu quyền dịch vụ, thiếu hành động và thiếu phạm vi tổ chức. Nhánh INC-07 của ca đã xác định nguyên nhân là vai trò mới thiếu phạm vi B.

Không tự kết luận mọi lỗi 403 hoặc giao dịch bị từ chối đều là cùng lỗi. Trong ca dùng kết luận INC-07 đã cho; trên hệ thật phải thu thập log/trace đúng giao dịch và thời điểm.

### 3.5. Báo cáo, API và các hệ nhận

Một báo cáo có thể đọc dữ liệu từ nguồn khác hoặc bản sao đã trích xuất. Một API có thể chạy bằng technical user riêng. Một ứng dụng giao dịch có thể kiểm quyền độc lập với People Profile.

Lập bản đồ:

| Hệ/kênh | Nguồn quyền | Nguồn dữ liệu | Cách thử |
|---|---|---|---|
| Core HR | Theo mô hình được triển khai | Hồ sơ nhân sự | Đọc/sửa trường và người mẫu |
| Payroll | Vai trò payroll và phạm vi | Kết quả cá nhân/kỳ | Xem được phép, từ chối ngoài quyền |
| Ứng dụng công việc | Vai trò nghiệp vụ và tổ chức | Giao dịch ứng dụng | Tạo A/B tại mốc ngày |
| Fiori | Catalog/role/backend theo kiến trúc | Dữ liệu ứng dụng | Mở app rồi thực hiện hành động |
| BI | Phân quyền báo cáo và dữ liệu | Dataset/model | Tổng hợp, drilldown, export |
| Tích hợp | Technical user và scope | API/file trong luồng | Kiểm có kiểm soát, không mượn quyền cá nhân |

Không điền một công nghệ BI hoặc một connector vào HR-07 khi đề chưa chỉ định. Điều bắt buộc là chứng minh đúng phạm vi trên kênh thực tế được giao.

## 4. Rà tất cả nguồn cấp quyền trước khi thu hồi

### 4.1. Gỡ một vai trò chưa chứng minh đã mất quyền

Một người có thể nhận cùng quyền qua nhiều nguồn:

- Vai trò được gán trực tiếp.
- Nhóm động hoặc nhóm tĩnh.
- Quan hệ quản lý, nhóm chức năng hoặc tổ chức.
- Vai trò tổng hợp/kế thừa theo cơ chế sản phẩm.
- Delegation/proxy hoặc ủy quyền còn hiệu lực.
- Quyền quản trị/hỗ trợ đặc biệt.
- Vai trò ở hệ đích được duy trì ngoài luồng đồng bộ HR.
- Quyền báo cáo, xuất file hoặc API riêng.

Danh sách này là các nguồn cần khảo sát, không khẳng định một sản phẩm luôn có toàn bộ. Nếu một nguồn không được triển khai, ghi không áp dụng.

Không mặc định một role mới hẹp hơn sẽ “phủ định” role cũ rộng hơn. Cần xác định quyền thực nhận từ tất cả nguồn còn tồn tại.

### 4.2. Bảng kiểm nguồn cấp

| Người dùng | Hành động cần kiểm | Đối tượng/phạm vi | Nguồn cấp | Thời hạn | Giữ/thu hồi/sửa |
|---|---|---|---|---|---|
| U-07 | Ghi yêu cầu A | Đơn vị A | Đọc từ hệ thực tế | Đến mốc chuyển | Thu hồi đúng nguồn |
| U-07 | Ghi yêu cầu B | Đơn vị B | Đọc từ hệ thực tế | Từ mốc chuyển | Cấp đủ phạm vi |
| QL-A | Sửa hồ sơ hiện tại NV-07 | Người đích | Kiểm mọi vai trò/quan hệ | Sau 16/07 | Phải bị từ chối |
| QL-B | Duyệt công B | Phần B | Kiểm cấu hình | Theo ca | Phải thành công |
| BI-A | Xem lương cá nhân | Mọi đường chi tiết | Report/role/data | Không được cấp trong ca | Phải bị từ chối |

Các dòng không thay cấu hình thật. Khi thực hành, thêm role/group ID và người quản lý quyền tương ứng.

### 4.3. Công cụ hỗ trợ trong SuccessFactors

User Role Search có thể tìm vai trò cấp một permission cho người dùng và một target user trong phạm vi hỗ trợ. Công cụ có giới hạn, như không hỗ trợ MDF RBP permissions làm tiêu chí tìm hoặc một số loại target. Vì vậy không dùng một kết quả “không thấy” làm bằng chứng bao phủ mọi loại quyền. [SAP Help — Searching Roles Granted to a User](https://help.sap.com/docs/successfactors-platform/using-role-based-permissions/searching-roles-granted-to-user?locale=en-us)

Cách dùng trong một điều tra phù hợp:

1. Chọn đúng access user, ví dụ QL-A.
2. Chọn đúng permission liên quan thao tác đang sai.
3. Chọn target NV-07 nếu công cụ hỗ trợ.
4. Ghi các vai trò cấp quyền và nhóm/quan hệ đi kèm.
5. Kiểm nguồn khác nằm ngoài khả năng công cụ.
6. Đối chiếu bằng giao dịch thực tế trong phạm vi cho phép.

Không dùng kết quả của QL-B để suy QL-A có quyền giống nhau chỉ vì cả hai đều được gọi là manager.

### 4.4. Thu hồi tại nguồn có thẩm quyền

Nếu vai trò A được cấp từ một nhóm nguồn, xóa assignment cục bộ ở đích có thể bị job đồng bộ cấp lại. Cần xác định nơi quyết định membership và sửa đúng nơi; sau đó kiểm đích sau lần đồng bộ tiếp theo.

Ngược lại, không xóa nhầm cả nhóm chung của nhiều người để thu hồi một nhân viên. Phải giới hạn thay đổi theo yêu cầu đã được phê duyệt, kiểm người bị tác động và những quyền vẫn cần giữ.

Một hồ sơ sửa quyền cần ghi:

~~~text
Quyền sai:
Nguồn cấp thực tế:
Người/nhóm bị tác động:
Lý do và quyết định nhân sự:
Mốc hiệu lực:
Thay đổi đã duyệt:
Người thực hiện:
Kết quả đồng bộ:
Kết quả thử quyền mới:
Kết quả thử quyền cũ:
~~~

## 5. Thời điểm hiệu lực và độ trễ đồng bộ

### 5.1. Đừng lấy ngày duyệt thay ngày chuyển quyền

DC-07 duyệt ngày 13/07 nhưng A kết thúc 15/07, B bắt đầu 00:00 ngày 16/07. Ngày duyệt là cơ sở chuẩn bị thay đổi; không cho U-07 quyền B sớm trong ca nếu chưa có yêu cầu riêng.

Cần tách:

| Mốc | Ví dụ ý nghĩa |
|---|---|
| Quyết định được duyệt | Cho phép chuẩn bị hoặc lên lịch thay đổi |
| Hiệu lực nhân sự | Khi phân công mới bắt đầu |
| Dữ liệu nguồn cập nhật | Khi hệ thống lưu được thông tin cần cấp/thu quyền |
| Job hoặc sự kiện đồng bộ | Khi danh tính/nhóm/role được chuyển sang đích |
| Quyền có hiệu lực tại đích | Khi ứng dụng thực kiểm đúng |
| Phiên thử | Khi người dùng đăng nhập/thực hiện thao tác để xác nhận |

Một job báo thành công trước 16/07 chưa chứng minh quyền B được giữ đúng đến mốc. Một lần mở báo cáo sau 16/07 cũng chưa chứng minh quyền A đã mất trên mọi ứng dụng.

### 5.2. Khoảng chờ phải được quản lý, không suy là thành công

Nếu cơ chế cấp quyền không chạy đúng lúc 00:00, doanh nghiệp cần có lịch thực hiện và biện pháp xử lý trong khoảng chuyển tiếp được thiết kế. Bài không tự đặt thời hạn đồng bộ cho mọi SAP product.

Trong ca HR-07, mục tiêu sau mốc vẫn rõ: B được làm việc đúng quyền, A bị từ chối. Nếu chưa đạt, ghi lỗi và kết quả thực tế; không đánh đạt chỉ vì “job sẽ chạy sau”.

### 5.3. Phiên mới và phiên đang mở

Sau chỉnh quyền, HR-07 yêu cầu thử bằng phiên mới. Điều này giúp tránh dùng một trạng thái cũ của phiên để đánh giá cấu hình mới.

Tuy nhiên, chỉ thử phiên mới chưa trả lời phiên đã mở trước chuyển đổi còn làm được gì. Với yêu cầu nghỉ việc hoặc kiểm soát tại mốc chặt chẽ, cần kiểm riêng phiên/tokens đã cấp theo khả năng sản phẩm và phương án phiên được triển khai.

Không khẳng định khóa user hoặc gỡ một role sẽ tự kết thúc mọi phiên ở mọi hệ. Thời hạn phiên, refresh token, SSO và ứng dụng đích phải được xác nhận. Đăng xuất ở identity provider cũng cần quan hệ với phiên ứng dụng theo cấu hình.

### 5.4. Phân biệt vô hiệu hóa, thu hồi quyền và xóa hồ sơ

| Hành động | Mục tiêu | Không tự thay thế |
|---|---|---|
| Thu hồi vai trò/phạm vi | Chấm dứt thao tác hoặc dữ liệu không còn cần | Không tự khóa mọi đường đăng nhập |
| Vô hiệu hóa tài khoản/đăng nhập | Chặn truy cập theo chính sách | Không xóa hồ sơ lịch sử |
| Xử lý phiên/tokens | Chấm dứt hoặc giới hạn truy cập còn tồn tại | Không sửa vai trò nguồn |
| Giữ lịch sử có quyền | Phục vụ đối chiếu/lưu trữ | Không cấp lại quyền người đã nghỉ |
| Xóa/purge theo quy trình | Quản lý dữ liệu theo chính sách riêng | Không phải cách mặc định thu hồi quyền ngay |

HR-07 yêu cầu chỉ người có quyền lưu trữ được tra lịch sử sau nghỉ. Không xóa NV-07 để làm U-07 không đăng nhập được; đó là hai mục tiêu khác nhau.


## 6. Ca HR-07: dữ kiện và ma trận mong đợi

### 6.1. Dữ kiện liên quan trực tiếp

NV-07 vào làm ngày **01/07/2026** theo **TD-07**, mã đăng nhập **U-07**. NS01 có hai đơn vị A/B:

| Khóa phân công | Từ ngày | Đến hết ngày | Đơn vị | Cost center | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

DC-07 được duyệt **13/07**, có hiệu lực từ **00:00 ngày 16/07**. Hai khoảng không hở/chồng. Vẫn một nhân viên khi nhập lại TD-07 hoặc DC-07 cùng mã/nội dung.

Các mã A/B là đơn vị nghiệp vụ; CC-A/B là đối tượng trách nhiệm chi phí. Đề chưa chỉ định role ID, nhóm danh tính hoặc authorization field. Khi thực hành phải đọc từ môi trường, không tự gọi CC-B là một authorization object.

### 6.2. Ma trận thử trước và sau điều chuyển

| Mốc | Người thực hiện | Thao tác | Mong đợi |
|---|---|---|---|
| 15/07 | U-07 | Nhập yêu cầu công việc cho A | Thành công theo quyền được giao |
| 15/07 | U-07 | Ghi cho B | Bị từ chối |
| 15/07 | U-07 | Tự duyệt công | Bị từ chối |
| 15/07 | U-07 | Xem lương người khác | Bị từ chối |
| Từ 16/07 | U-07 | Nhập yêu cầu cho B | Thành công |
| Từ 16/07 | U-07 | Ghi cho A | Bị từ chối |
| Từ 16/07 | QL-B | Duyệt công B | Thành công theo ca |
| Từ 16/07 | QL-A | Sửa hồ sơ hiện tại NV-07 | Bị từ chối |

Mỗi phép thử phải dùng đúng tài khoản. Chạy bằng admin rồi đổi trường “nhân viên” sang NV-07 không chứng minh U-07 bị giới hạn đúng.

Không kiểm chỉ nút có xuất hiện hay không. Hãy thử hành động trên dữ liệu giả của ca, ghi phản hồi và kiểm kết quả không được ghi ở đích khi phải từ chối. Nếu thao tác bị chặn ở UI nhưng cùng tài khoản vẫn làm được qua một đường khác trong phạm vi được thử, yêu cầu chưa đạt.

### 6.3. Kiểm dữ liệu đích theo ngày

Trước thử quyền, xác nhận:

1. U-07 liên hệ đúng NV-07.
2. Không có tài khoản thứ hai vô tình nhận role A hoặc B cho cùng người.
3. Job/assignment nguồn đúng ngày hiệu lực.
4. Thuộc tính tổ chức dùng trong nhóm/quyền đã nhận đúng ở hệ đích.
5. Phiên thử dùng đúng tenant, client và môi trường.
6. Quyền được kiểm là quyền của ứng dụng thực tế, không chỉ People Profile.

Nếu MAP-07 làm hệ đích chưa nhận DC-07 do thiếu CC-B, dữ liệu và quyền có thể chưa đồng nhất. Theo ca phải ghi MAP-07, chặn chốt lương NV-07, đồng bộ CC-B, gửi bù DC-07 và đối chiếu hai khoảng. Chỉ bỏ chặn sau HR/kế toán xác nhận.

MAP-07 không tự chứng minh vai trò A đã mất hoặc B đã đủ. Sau sửa dữ liệu vẫn cần thử quyền riêng.

### 6.4. Thử ngày biên

Nếu công cụ hỗ trợ mô phỏng ngày, dùng chức năng được giao; nếu không, dùng môi trường/bản sao chuẩn bị cho các mốc và lưu rõ cách tái hiện. Không đổi đồng hồ máy chủ sản xuất để kiểm một bài học.

Các mốc cần quan sát:

~~~text
15/07: quyền A đúng, B bị từ chối
16/07: quyền B đúng, A bị từ chối
Sau chỉnh quyền: thử lại bằng phiên mới
Sau đồng bộ tiếp theo: quyền A không tự được cấp lại
~~~

Giữ trường thời gian có múi giờ. Khi đọc log UTC, quy đổi rõ sang giờ Việt Nam trước so với 00:00 hoặc 08:10 trong ca. Không thay ngày hiệu lực chỉ vì timestamp hiển thị ở múi giờ khác.

## 7. Tái hiện quyền A còn sót trên bản sao

### 7.1. Mục đích của nhánh lỗi

HR-07 yêu cầu cố ý giữ nhầm vai trò A trên bản sao để tái hiện lỗi, rồi thu hồi đúng nguồn cấp và thử lại bằng phiên mới. Đây là nhánh thực hành được cho, không thực hiện trên dữ liệu thật.

Không cần tạo thêm quyền nhạy cảm ngoài tình huống. Chỉ giữ đúng quyền A mà bộ ca đang kiểm, ghi nguồn cấp và ảnh hưởng. Không cấp toàn bộ HR/payroll để làm lỗi dễ thấy.

### 7.2. Trình tự tái hiện

1. Ghi trạng thái đúng hoặc cấu hình gốc của bản sao để có thể đối chiếu.
2. Cho DC-07 có hiệu lực ở 16/07, giữ nguồn cấp vai trò A có chủ đích.
3. Đăng nhập U-07 bằng phiên thử.
4. Thực hiện yêu cầu cho B để xác nhận quyền mới.
5. Thử yêu cầu cho A.
6. Nếu A vẫn thành công, ghi kết quả lỗi cùng mã yêu cầu và dữ liệu đã ghi.
7. Kiểm các nguồn cấp thực sự cho phép A.
8. Xác nhận phạm vi sửa được duyệt.
9. Thu hồi tại nguồn có thẩm quyền, đồng bộ và kiểm đích.
10. Dùng phiên mới thử B thành công, A bị từ chối.
11. Kiểm lại sau lần đồng bộ tiếp theo để chắc A không quay lại.
12. Lưu bằng chứng cấu hình và giao dịch trước/sau.

Không dùng việc B thành công để kết luận toàn bộ quyền đã đúng. Lỗi ở nhánh này chính là A vẫn còn được phép.

### 7.3. Bảng bằng chứng trước/sau

| Nội dung | Trước sửa | Sau sửa |
|---|---|---|
| Người dùng và môi trường | U-07, bản sao xác định | Cùng phạm vi thử |
| Phân công | B từ 16/07 | Giữ đúng DC-07 |
| Nguồn cấp quyền A | Vai trò/nhóm thực tế còn tồn tại | Đã thu hồi đúng nguồn |
| Quyền B | Ghi kết quả | Phải thành công |
| Quyền A | Thành công ngoài mong đợi của ca | Phải bị từ chối |
| Phiên | ID/thời điểm nếu công cụ cung cấp | Phiên mới |
| Lần đồng bộ | Trạng thái và thời gian | Không cấp lại A |
| Người thực hiện | Có danh tính và yêu cầu | Có danh tính và yêu cầu |
| Giao dịch mẫu | Mã và kết quả | Mã và kết quả |

Chỉ xóa vai trò tại đích trong khi nhóm nguồn còn nguyên là xử lý chưa bền vững. Chỉ sửa tiêu chí nhóm nhưng chưa kiểm membership và ứng dụng đích cũng chưa đủ bằng chứng hoàn tất.

### 7.4. Nếu quyền vẫn còn sau sửa

Khoanh vùng có thứ tự:

| Câu hỏi | Hành động kiểm |
|---|---|
| Đã sửa đúng nguồn chưa? | Đọc assignment, nhóm hoặc provisioning source |
| Có nguồn thứ hai không? | Tìm role, quan hệ, proxy/delegation khác |
| Thay đổi đã được áp dụng chưa? | Kiểm job/trạng thái cập nhật và dữ liệu tại đích |
| Phiên đang dùng là phiên nào? | Đăng xuất/đăng nhập mới theo quy trình |
| Thao tác đang kiểm ở hệ khác không? | Xác định backend và mô hình quyền của ứng dụng |
| Có cơ chế đặc quyền không? | Kiểm tài khoản/proxy/admin used trong lần thử |
| Kết quả có chỉ là dữ liệu cũ hiển thị? | Thử hành động mới và xác nhận dữ liệu ghi thực tế |

Không chạy lại cùng một thao tác nhiều lần rồi kết luận sẽ tự hết. Mỗi lần thử lại cần có thay đổi hoặc bằng chứng mới giải thích điều đang kiểm.

## 8. Nhánh INC-07: thấy app nhưng thiếu phạm vi B

### 8.1. Dữ kiện không được đổi

Trong nhánh Fiori riêng:

- Lúc **08:10 ngày 16/07**, U-07 vẫn thấy ứng dụng.
- Thao tác cho B bị từ chối.
- **INC-07** xác định vai trò mới thiếu phạm vi B.
- Sau phê duyệt và chỉnh đúng phạm vi, thử lại **09:00 bằng phiên mới**.
- Yêu cầu cho B thành công.
- Yêu cầu cho A vẫn bị từ chối.
- Đính kèm cả kết quả trước và sau.

Nhánh này khác nhánh giữ thừa quyền A. Một nhánh kiểm thiếu quyền mới, một nhánh kiểm thừa quyền cũ. Không cộng các giả định thành một sự cố duy nhất hoặc đổi thời gian ca.

### 8.2. Chẩn đoán có căn cứ

Việc app vẫn hiển thị cho biết có một phần nội dung khởi chạy được cấp; chưa chứng minh quyền backend đủ cho B. Theo kết luận của INC-07, sửa phạm vi tổ chức thiếu, không cấp một role quản trị rộng để bỏ qua.

Bản ghi sự cố nên có:

~~~text
Mã: INC-07
User: U-07
Ngày và múi giờ: 16/07, giờ Việt Nam
Lần trước sửa: 08:10
Ứng dụng/hệ đích thực tế:
Hành động và dữ liệu B đã thử:
Phản hồi từ chối:
Vai trò và phạm vi thiếu đã xác nhận:
Người phê duyệt:
Thay đổi đúng phạm vi:
Lần thử lại: 09:00, phiên mới
Kết quả B:
Kết quả A:
Bằng chứng trước/sau:
~~~

Đề không cung cấp app ID hoặc authorization object; lấy từ môi trường được giao. Không bịa mã lỗi hoặc log trace làm bằng chứng.

### 8.3. Nghiệm thu cần cặp kiểm dương và âm

| Thử 09:00 | Kết quả mong đợi | Ý nghĩa |
|---|---|---|
| U-07 tạo yêu cầu B | Thành công | Quyền mới đủ dùng |
| U-07 tạo yêu cầu A | Bị từ chối | Quyền cũ không bị mở lại |
| U-07 xem lương người khác | Bị từ chối theo phạm vi ca | Sửa B không mở rộng dữ liệu nhạy cảm |

Không kết luận đã giải quyết chỉ bằng ảnh B thành công. Nếu cấp B theo cách làm U-07 có toàn NS01, phép thử A sẽ phát hiện mở rộng ngoài yêu cầu.

Không xóa ứng dụng khỏi U-07 nếu họ vẫn cần dùng nó cho B. Thu hồi phải nhắm đúng thao tác/phạm vi đã mất nhu cầu, giữ khả năng làm việc hợp lệ.

## 9. Xử lý lịch sử mà không mở lại quyền hiện tại

### 9.1. Tình huống OT-07

NV-07 thuộc A đến hết 15/07. Phiếu OT-07 bị bỏ sót gồm 2 giờ thêm **ngày 14/07**. QL-A xác nhận ngày **05/08**; HR duyệt bổ sung ngày **06/08** qua quy trình hồi tố.

Theo ca:

- Không cấp lại quyền quản lý hồ sơ hiện tại cho QL-A.
- Giữ nguyên L-07 đã khóa.
- Nhóm lương đọc OT-07 đã duyệt để chạy hồi tố.
- Không sửa trực tiếp L-07 hoặc tự duyệt tệp chi.
- RET-07 ghi chênh lệch 150.000 về CC-A theo ngày làm việc gốc.
- Phương án chuyển khoản sang CC-B bị bác.

Quyền của QL-A ở đây là xác nhận một dữ kiện lịch sử trong quy trình được giao. Nó không tự bao gồm xem mọi kết quả lương, sửa Job Information hiện tại hoặc duyệt công B.

### 9.2. Mô tả ngoại lệ đủ hẹp

Một yêu cầu xử lý lịch sử cần ghi:

| Thành phần | Giá trị cần kiểm |
|---|---|
| Mục đích | Xác nhận công bị bỏ sót ngày 14/07 |
| Người/đối tượng | NV-07 và OT-07 |
| Thao tác | Xác nhận/đọc theo quy trình, không sửa hồ sơ hiện tại |
| Khoảng dữ liệu | Ngày gốc và tài liệu cần thiết |
| Người duyệt | HR theo ca và các bước payroll liên quan |
| Kết quả | RET-07 150.000 CC-A |
| Điều cấm | Sửa L-07, tự duyệt chi, mở lại quyền quản lý hiện tại |
| Thời hạn | Theo yêu cầu cụ thể của quy trình triển khai |
| Bằng chứng | Người, thời gian, hành động và kết quả |

Không tự thêm một thời hạn số ngày cho ca vì đề chưa cho. Khi triển khai, ngoại lệ phải có phạm vi và điểm kết thúc rõ theo thiết kế được duyệt.

### 9.3. Tách quyền nhìn dữ liệu và quyền phê duyệt

Nhóm lương cần đọc phiếu đã duyệt không có nghĩa PAY-LAP được duyệt bảng hoặc phát hành lệnh chi. Quyền hành động trong chuỗi:

~~~text
QL-A xác nhận dữ kiện lịch sử
    → HR duyệt bổ sung
    → nhóm lương xử lý phần chênh
    → PAY-DUYET kiểm tra
    → kế toán ghi sổ
    → thủ quỹ lập tệp
    → người có ủy quyền duyệt chi độc lập
~~~

Các vai trò và bước là dữ kiện học tập. Cần kiểm thực thi trên từng ứng dụng, kể cả đường import, batch hoặc API nếu chúng thuộc phạm vi triển khai. Không chỉ thử UI rồi cho rằng quy trình không thể bị bỏ qua.

### 9.4. Bằng chứng số tiền dùng để kiểm giới hạn thay đổi

Không cần chép toàn bộ bảng lương vào hồ sơ quyền. Chỉ cần những số giải thích giới hạn của nghiệp vụ:

~~~text
OT-07: 2 × 75.000 = 150.000
RET-07: chỉ phần chênh 150.000
L-07: giữ nguyên 9.700.000
Cost center phần chênh: CC-A
~~~

Nếu người dùng sửa được L-07 hoặc tự tạo khoản thứ hai khi phát lại OT-07, có thể liên quan cả quyền chức năng lẫn cơ chế xử lý trùng. Phải ghi rõ hai vấn đề; không coi thu hồi role là chắc chắn giải quyết mọi lỗi idempotency.

## 10. Nhánh nghỉ việc TV-07

### 10.1. Mốc và điều kiện của ca

TV-07 có hiệu lực từ **00:00 ngày 01/09**. Thử riêng trên bản sao, không tính thêm lương.

Kết quả phải đạt:

| Đối tượng | Sau mốc 01/09 |
|---|---|
| U-07 đăng nhập | Bị từ chối theo yêu cầu ca |
| U-07 thực hiện giao dịch | Bị từ chối |
| Người không có quyền lưu trữ | Không được dùng lịch sử ngoài quyền |
| Người có quyền lưu trữ | Được tra lịch sử trong phạm vi |
| Hồ sơ NV-07 | Không bị nhân bản hoặc tự xóa để thực hiện chặn quyền |

Một số sản phẩm có thể hỗ trợ quyền alumni hoặc tự phục vụ sau nghỉ theo cấu hình riêng. HR-07 không cấp ngoại lệ đó cho U-07; không bật thêm để thay yêu cầu phải từ chối.

### 10.2. Kiểm toàn bộ đường truy cập trong phạm vi

Danh sách cần được điều chỉnh theo kiến trúc:

- Đăng nhập trực tiếp nếu tồn tại.
- Đăng nhập SSO.
- Phiên ứng dụng đã mở trước mốc.
- Mobile hoặc phương thức truy cập khác được cấp.
- Vai trò HR, payroll, ứng dụng công việc và BI.
- Proxy/delegation hoặc ủy quyền còn gắn với U-07.
- Export/scheduled report do người dùng sở hữu nếu thuộc phạm vi.
- Tài khoản phụ hoặc quyền đặc biệt đã biết của cùng người.

Không tự suy NV-07 có tài khoản ở mọi hệ. Lập inventory thật rồi thử những đường hiện có.

Quyền của technical account phục vụ payroll/hậu xử lý cần được đánh giá riêng. Không khóa một tài khoản tích hợp dùng chung chỉ vì một nhân viên nghỉ; cũng không để người đã nghỉ giữ cách sử dụng tài khoản chung để tiếp tục truy cập.

### 10.3. Đồng bộ trạng thái qua hệ danh tính

Nếu dùng SAP Cloud Identity Services, cách xử lý người inactive phụ thuộc connector version, filter, transformation và job. Tài liệu Identity Provisioning mô tả các thuộc tính chọn active/inactive và phạm vi đọc theo ngày; không mặc định một thay đổi status HR sẽ đến mọi target ngay lập tức. [SAP Help — SAP SuccessFactors in Identity Provisioning](https://help.sap.com/docs/IDENTITY_AUTHENTICATION/cloud-identity-services/sap-successfactors)

Cần xác nhận từng lớp:

~~~text
TV-07 đúng và có hiệu lực
    → trạng thái người dùng nguồn đúng
    → job/sự kiện chọn được thay đổi
    → mapping trạng thái/nhóm đúng
    → target đã vô hiệu hóa hoặc thu hồi theo thiết kế
    → đăng nhập và giao dịch thực tế bị từ chối
~~~

Không áp một cú pháp filter OData vào connector SCIM chỉ vì cùng tên property. Dùng đúng tài liệu và cấu hình môi trường; không thay filter hàng loạt trên hệ thật như một bước luyện tập.

### 10.4. Job thành công không thay phép thử đích

Kiểm log cần có người dùng, thời điểm, target và kết quả thay đổi. Tổng job “success” có thể không giải thích U-07 đã được chọn hoặc bị bỏ qua do filter.

Nếu user đã được provision bởi một job trước, cách thay/reset job có thể ảnh hưởng xử lý xóa/vô hiệu hóa. SAP nêu các lưu ý về full/delta read, lỗi job và liên hệ job đã provision khi đồng bộ người inactive. [SAP Help — Setting Up SuccessFactors with Identity Authentication and Provisioning](https://help.sap.com/doc/0a7a999a75874cd394bba2d4c2ae6619/2611/en-US/SF_PLT_SF-IAS_Integration_Admin_en.pdf#page=166)

Do đó không kết luận đã thu hồi vì tạo một job mới báo xanh. Cần kiểm đối tượng U-07 tại target và thử đăng nhập/giao dịch theo ca.

### 10.5. Phiên còn tồn tại sau nghỉ việc

Trong bản sao, nếu có phiên trước mốc, kiểm việc tiếp tục mở/ghi giao dịch sau 00:00. Kết quả phải phù hợp yêu cầu từ chối của HR-07. Nếu phiên còn quyền, ghi rõ là vấn đề xử lý session hoặc authorization đang có hiệu lực, không che bằng cách chỉ thử màn hình login mới.

Cách kết thúc phiên và vô hiệu hóa tokens phụ thuộc sản phẩm. Nhóm Operations cần dùng chức năng được hỗ trợ, lưu bằng chứng và không khẳng định một thao tác ở IdP đã bao phủ mọi ứng dụng khi chưa kiểm.

### 10.6. Lưu trữ lịch sử không cấp quyền người đã nghỉ

Sau TV-07, người có nhiệm vụ lưu trữ vẫn có thể cần xem hai phân công, công tháng 7 hoặc RET-07 trong phạm vi. Đây là quyền của người lưu trữ, không phải quyền giữ lại cho U-07.

Cần tách:

| Loại yêu cầu | Kiểm đúng |
|---|---|
| U-07 truy cập sau nghỉ | Từ chối |
| Nhân viên khác xem lịch sử NV-07 ngoài nhiệm vụ | Từ chối |
| Nhóm lưu trữ tra bằng chứng được giao | Cho phép trong phạm vi |
| Sửa lại dữ liệu lịch sử | Chỉ theo quy trình riêng và quyền được duyệt |
| Xóa/purge | Không thuộc thao tác thu hồi của bài nếu chưa được giao |

Không cần thêm kỳ lương hoặc tính phép sau 01/09 để thử quyền. Nhánh TV-07 chỉ nhằm kiểm kết thúc truy cập và giữ lịch sử có kiểm soát.


## 11. Kiểm dữ liệu nhạy cảm, drilldown và audit

### 11.1. BI-A, BI-AB và BI-0 trong HR-07

Dữ kiện ca:

- **BI-A** chỉ thấy số người tổng hợp của A.
- **BI-AB** thấy số người tổng hợp của A và B.
- **BI-0** không thấy dữ liệu.
- Cả ba không được xem lương cá nhân qua chi tiết hoặc xuất tệp.

Để nghiệm thu, dùng hai loại kiểm:

| Tài khoản | Tổng hợp | Drilldown/xuất lương |
|---|---|---|
| BI-A | A: ngày 15/07 là 10; ngày 16/07 là 9 | Bị từ chối/không có dữ liệu lương cá nhân |
| BI-AB | 15/07: A10+B7=17; 16/07: A9+B8=17 | Bị từ chối/không có dữ liệu lương cá nhân |
| BI-0 | Không có dữ liệu | Không có dữ liệu |

Không biến việc BI-A thấy một số tổng hợp thành quyền xem chi tiết nhân viên A. Nếu báo cáo cung cấp drilldown nhưng bị chặn, lưu kết quả từ chối mà không tải dữ liệu thử.

Khi đếm, dùng định danh người và ngày hiệu lực, không cộng hai dòng phân công NV-07/A/B thành hai người. Sau TV-07 theo nhánh riêng, tổng người khác nhau còn 16 theo đề; không đưa dữ kiện này vào bảng lương thử.

### 11.2. Read Audit cho dữ liệu nhạy cảm

SAP SuccessFactors có Read Audit để cấu hình các trường nhạy cảm theo module và ghi access log; cấu hình cần bật read access logging và chỉ định trường phù hợp. [SAP Help — Configuring Read Audit](https://help.sap.com/docs/successfactors-platform/implementing-and-managing-data-protection-and-privacy/configuring-read-audit)

Read audit report có thể chứa người đọc, người chịu tác động, module, timestamp, kênh và trường nhạy cảm. Timestamp thường được thể hiện ở UTC; khi so với 08:10/09:00 giờ Việt Nam, phải quy đổi rõ. [SAP Help — Interpreting Read Audit Report](https://help.sap.com/docs/SAP_SUCCESSFACTORS_PLATFORM/implementing-and-managing-data-protection-and-privacy/interpreting-read-audit-report?locale=en-us%2F1000)

Trong ca:

- Nếu BI-A/BI-AB cố drilldown lương, ghi kết quả bị từ chối.
- Nếu có access log, lưu mã audit, user, subject, thời gian và kết quả; che giá trị nhạy cảm.
- Không tạo hàng loạt lượt đọc chỉ để có log dài.
- Nếu môi trường không bật Read Audit, ghi đây là thiếu cấu hình cần xác nhận, không tuyên bố không có lượt đọc.

Employee Central Payroll cũng có Read Access Logging cho dữ liệu nhạy cảm; cơ chế và trường phải đọc theo hệ payroll triển khai. [SAP Help — Read Access Logging for ECP](https://help.sap.com/docs/successfactors-employee-central-payroll/implementing-employee-central-payroll-based-on-sap-human-capital-management-for-sap-s4hana/read-access-logging)

### 11.3. Change Audit cho vai trò và nguồn cấp

Change Audit có thể theo dõi thay đổi dữ liệu cá nhân, cấu hình, role-based permissions và proxy assignments trong phạm vi được hỗ trợ. Báo cáo ghi ai thay đổi, thay đổi gì và khi nào. [SAP Help — Creating Change Audit Reports](https://help.sap.com/docs/successfactors-platform/creating-change-audit-reports), [SAP Help — Audit Trail Overview](https://help.sap.com/docs/successfactors-platform/implementing-and-managing-data-protection-and-privacy/audit-trail-overview)

Đối với nhánh giữ nhầm A và INC-07:

- Lưu change audit của role/group/assignment đã sửa nếu có.
- Liên hệ audit với mã yêu cầu và người phê duyệt.
- Kiểm timestamp theo UTC/local.
- Không dùng ảnh chụp role hiện tại làm lịch sử nếu change audit có thể cung cấp bằng chứng tốt hơn.
- Nếu audit có giới hạn 48 giờ tải báo cáo hoặc dữ liệu đã purge theo chính sách, lưu bản được phép trong kho kiểm thử.

Không đặt một mã audit giả định trong bài. Chỉ dùng ID thực tế của môi trường.

### 11.4. Nguyên tắc tối thiểu hóa bằng chứng

Bằng chứng quyền nên cho thấy:

~~~text
Người dùng nào
    thực hiện hành động gì
    trên phạm vi nào
    tại thời điểm nào
    kết quả cho phép/từ chối ra sao
    ai thay đổi nguồn quyền và theo yêu cầu nào
~~~

Không cần giữ:

- Toàn bộ file lương cá nhân.
- Số tài khoản ngân hàng.
- Payload chứa thông tin không liên quan.
- Danh sách tất cả nhân viên khi chỉ kiểm NV-07.
- Ảnh màn hình có nhiều dữ liệu nhạy cảm không cần thiết.

Dùng mã NV-07 hoặc giá trị đã che theo chính sách. Nếu phải chứng minh BI-AB có tổng 17, có thể dùng tổng số và mã ca, không đính kèm lương từng người.

## 12. Bài thực hành HP-003

### 12.1. Đề bài

Dùng đúng dữ kiện HR-07 và các quy tắc quyền trong bài. Trả lời trước khi xem phần tự đối chiếu:

1. Viết ma trận quyền cho U-07/QL-A/QL-B tại 15/07 và 16/07.
2. Tại sao U-07 thấy ứng dụng sau 16/07 nhưng vẫn có thể bị từ chối thao tác cho B?
3. Nhánh giữ nhầm role A trên bản sao cần lưu các bằng chứng nào trước và sau thu hồi?
4. INC-07 yêu cầu thử gì lúc 08:10 và 09:00? Vì sao phải thử cả B thành công và A bị từ chối?
5. Nêu những nguồn cấp quyền cần rà trước khi kết luận đã thu hồi role A.
6. OT-07 ngày 14/07 được QL-A xác nhận 05/08. Vì sao không mở lại quyền quản lý hiện tại của QL-A?
7. TV-07 hiệu lực 01/09. Phân biệt thu hồi role, vô hiệu hóa đăng nhập, xử lý phiên và giữ quyền lưu trữ.
8. BI-A, BI-AB, BI-0 phải thấy gì và không được thấy gì?
9. Nêu bằng chứng Read Audit/Change Audit cần dùng nếu môi trường có cấu hình.
10. Nếu job đồng bộ báo thành công nhưng U-07 vẫn ghi được A, khoanh vùng theo thứ tự nào?
11. Vì sao không tạo U-07-B để làm quyền B hoạt động?
12. Soạn một checklist nghiệm thu cho quyền sau chuyển đơn vị và sau nghỉ việc.

### 12.2. Tự đối chiếu

**Câu 1:** Ngày 15/07 U-07 chỉ nhập A; ghi B, tự duyệt hoặc xem lương người khác bị từ chối. Từ 16/07 U-07 nhập B, ghi A bị từ chối; QL-B duyệt B; QL-A sửa hồ sơ hiện tại NV-07 bị từ chối.

**Câu 2:** Thấy app chỉ chứng minh một phần quyền khởi chạy/nội dung. Backend/service hoặc phạm vi tổ chức cho B có thể thiếu; đó là tình huống INC-07.

**Câu 3:** Trạng thái trước, user/môi trường, nguồn cấp role A còn giữ, giao dịch A thành công ngoài mong đợi, người phê duyệt thu hồi, thay đổi nguồn, trạng thái đồng bộ, phiên mới và kết quả sau: B thành công, A bị từ chối.

**Câu 4:** 08:10 ghi B bị từ chối do thiếu phạm vi B; sau chỉnh đúng 09:00 phiên mới, B thành công và A vẫn bị từ chối. Cặp kiểm dương/âm chứng minh vừa cấp đúng vừa không mở rộng.

**Câu 5:** Role trực tiếp, nhóm động/tĩnh, quan hệ quản lý, role kế thừa, proxy/delegation, quyền đặc biệt, role ở hệ đích, báo cáo/export/API nếu thuộc scope. Sau đó sửa đúng nguồn có thẩm quyền.

**Câu 6:** QL-A chỉ xác nhận dữ kiện lịch sử OT-07 ngày 14/07 qua quy trình hồi tố. Quyền sửa hồ sơ hiện tại sau 16/07 là quyền khác; mở lại sẽ vi phạm phân tách thời gian và phạm vi.

**Câu 7:** Thu hồi role giới hạn thao tác; vô hiệu hóa account chặn đăng nhập theo hệ; xử lý phiên/tokens giải quyết truy cập còn tồn tại; quyền lưu trữ riêng để tra lịch sử. Không xóa NV-07 để thay các bước này.

**Câu 8:** BI-A tổng A; BI-AB tổng A+B; BI-0 không dữ liệu. Cả ba không drilldown hoặc export lương cá nhân.

**Câu 9:** Read Audit: user đọc, subject, module/trường, timestamp UTC, kênh và kết quả. Change Audit: role/group/assignment/proxy, thay đổi gì, ai, lúc nào, yêu cầu phê duyệt.

**Câu 10:** Kiểm nguồn role/group/relationship → dữ liệu hiệu lực 16/07 → job/queue đồng bộ → role/permission đích → session mới → backend/service app → nguồn quyền thứ hai/proxy. Ghi kết quả từng bước.

**Câu 11:** Tạo U-07-B làm sai định danh và che lỗi cấp quyền/phạm vi. Giữ một tài khoản, sửa đúng nguồn role/scope.

**Câu 12:**

~~~text
[ ] Quyết định DC-07 và ngày hiệu lực được xác nhận
[ ] Dữ liệu đích phản ánh A/B đúng khoảng
[ ] Nguồn quyền A/B được rà và có phê duyệt
[ ] 15/07: A được, B bị từ chối
[ ] 16/07: B được, A bị từ chối
[ ] INC-07 nếu có: lỗi, sửa, thử lại bằng phiên mới
[ ] Không có role/proxy/nhóm cũ mở quyền ngoài yêu cầu
[ ] BI-A/AB/0 đúng tổng, không lộ lương chi tiết
[ ] Audit/log được lưu tối thiểu, che dữ liệu
[ ] TV-07 bản sao: đăng nhập/giao dịch bị từ chối
[ ] Phiên cũ/tokens được xử lý theo thiết kế
[ ] Người lưu trữ vẫn tra lịch sử đúng phạm vi
[ ] HR/Operations/Data Analytics ký hoặc xác nhận phần việc
~~~

## 13. Cầu nối với dữ liệu và chi phí HR-07

Quyền không tách rời dữ liệu nghiệp vụ. Sau khi quyền đúng, kiểm các kết quả theo phạm vi:

| Nội dung | Mong đợi |
|---|---|
| Số nhân viên 15/07 | A 10, B 7, tổng 17 |
| Số nhân viên 16/07/31/07 | A 9, B 8, tổng 17 |
| Chi phí L-07 | CC-A 4.400.000; CC-B 5.300.000 |
| Hồi tố OT-07 | 150.000 về CC-A |
| Chứng từ bổ sung | JL-RET-07/BK-RET-07 một lần |
| Sau TV-07 nhánh riêng | Tổng người khác nhau còn 16 |
| Chi tiết lương qua BI | Không cho cả BI-A/BI-AB/BI-0 |

Nếu một người có quyền mới nhưng báo cáo dữ liệu vẫn lấy snapshot cũ, tách lỗi đồng bộ quyền với lỗi đồng bộ dữ liệu. Không sửa dữ liệu để che quyền thiếu hoặc mở quyền rộng để xem một dòng.

ERP nghiệp vụ đối chiếu công, payroll, sổ cái; ERP triển khai nộp nhật ký MAP-07/INC-07; SAP Functional truy khoảng A/B đến chi phí; Operations chứng minh revoke/transaction; Data Analytics đối chiếu số người theo ngày, chi phí theo kỳ và quyền báo cáo.

## 14. Các lỗi hay gặp khi vận hành quyền

| Lỗi | Cách xử lý có căn cứ |
|---|---|
| Xóa một role ở đích nhưng job cấp lại | Tìm và sửa nguồn membership/assignment |
| Tạo tài khoản thứ hai để tránh thiếu quyền | Giữ identity, sửa scope đúng |
| Thấy app nên kết luận đủ quyền | Thử giao dịch backend/phạm vi |
| Gỡ role cũ nhưng bỏ qua proxy | Rà delegation/proxy và nguồn tương đương |
| Cấp toàn NS01 để sửa B | Cấp đúng phạm vi B, thử âm với A |
| Dùng role admin để kiểm thử | Dùng tài khoản nghiệp vụ đúng vai trò |
| Xóa hồ sơ khi nghỉ việc | Thu hồi/vô hiệu hóa theo quy trình, giữ lịch sử có quyền |
| Cho QL-A sửa hồ sơ hiện tại để xử lý OT | Tạo ngoại lệ lịch sử hẹp, không mở quyền hiện tại |
| Chỉ xem job log xanh | Thử quyền tại đích và phiên mới |
| Đính kèm bảng lương toàn bộ vào ticket | Tối thiểu hóa dữ liệu và che trường nhạy cảm |
| Chỉ kiểm số tổng BI | Thử drilldown/export bị từ chối |
| Quy đổi UTC sai ngày biên | Ghi timezone và quy đổi rõ |

### 14.1. Nếu quyền thay đổi chưa áp dụng

Giữ trạng thái “chưa hoàn tất”, nêu user, scope, nguồn, mốc hiệu lực và bước chờ. Không đánh pass vì thay đổi đã được phê duyệt nhưng chưa được đích xử lý.

Nếu cần biện pháp tạm, ghi người phê duyệt, thời hạn và cách thu hồi; không cấp quyền quản trị rộng để giải quyết nhanh một giao dịch.

### 14.2. Nếu yêu cầu nghiệp vụ mâu thuẫn

Ví dụ người quản lý muốn vừa bị cấm sửa hồ sơ hiện tại vừa cần xử lý một OT lịch sử. Tách mục đích, phạm vi ngày, trường và bước phê duyệt. Nếu sản phẩm không hỗ trợ quyền hẹp như yêu cầu, nêu giới hạn và xin quyết định thiết kế; không âm thầm mở quyền rộng hơn.

## 15. Mẫu hồ sơ kiểm quyền

~~~text
Mã ca:
Môi trường/tenant/client:
Sản phẩm/release:
Người dùng thử:
Đối tượng/target:
Dữ liệu nhạy cảm liên quan:
Mốc hiệu lực và timezone:
Nguồn cấp quyền:
Quyền mong đợi:
Hành động thử:
Kết quả mong đợi:
Kết quả quan sát:
Mã yêu cầu/inc:
Phiên và kênh:
Audit/log:
Sai lệch:
Người phê duyệt sửa:
Kết quả thử lại:
Kết luận theo từng quyền:
~~~

Không ghi “quyền đúng” ở mức toàn hệ nếu chỉ thử một ứng dụng. Kết luận phải nói rõ action, target, thời gian và kênh nào đã được kiểm.

## 16. Tiêu chí nghiệm thu cuối

### Sau điều chuyển

- Dữ liệu DC-07 có hiệu lực đúng 16/07.
- U-07 làm được B, không làm được A sau mốc.
- QL-B duyệt B; QL-A không sửa hồ sơ hiện tại.
- Quyền kế thừa/nhóm cũ được rà; không có đường phụ mở A.
- INC-07 được sửa và thử phiên mới nếu nhánh áp dụng.
- Không tạo tài khoản khác cho NV-07.
- BI tổng hợp đúng A/B, không lộ lương chi tiết.
- Audit/log đủ để biết ai thay đổi và ai thử.

### Sau nghỉ việc TV-07

- Trạng thái nhân viên/quyền nguồn đúng mốc 01/09.
- U-07 đăng nhập và giao dịch bị từ chối theo ca.
- Phiên/tokens còn tồn tại được xử lý theo thiết kế.
- Các target hệ nhận đã được đồng bộ và kiểm thực tế.
- Người lưu trữ đúng quyền tra lịch sử.
- Không xóa dữ liệu lịch sử hoặc lộ payroll.
- Có bằng chứng job, đích, thử login/giao dịch và audit phù hợp.

Kết luận tốt phải chỉ ra **người nào, quyền nào, phạm vi nào, có hiệu lực khi nào, được cấp từ đâu, đã thử qua kênh nào và bằng chứng nào chứng minh kết quả**. Với HR-07, giữ nguyên U-07 và NV-07, thay đúng phạm vi A/B theo ngày, xử lý OT-07 hẹp theo lịch sử và kết thúc quyền truy cập khi TV-07 có hiệu lực.
