# Chọn cách chia sẻ dữ liệu giữa các space liên quan

> **Trọng tâm bài học:** Chọn đường dùng lại dữ liệu giữa các space theo đúng mục đích hiện hành hoặc kỳ chốt, rồi kiểm chứng tập chứng từ, ngữ nghĩa và phạm vi được phép. **Nguyên tắc cốt lõi:** Share là tham chiếu chứ không tự tạo bản chốt hay bảo đảm độ mới; chỉ chấp nhận đúng đường dữ liệu có bằng chứng về khóa, số tiền, danh tính, mốc nguồn và trách nhiệm vòng đời.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt shared reference, view nhận, persistence và transport định nghĩa để chọn đúng sản phẩm cần dùng lại.
2. Lập hợp đồng nguồn–nhận có grain, khóa, NET/COST/currency, persona, dependencies và chủ xử lý thay đổi.
3. Tính và đối chiếu bộ số S1/S2 cho U_A/U_AB; phát hiện mất dòng 0, join nhân dòng, bù trừ và append sai snapshot.
4. Tách kiểm quyền trên đường tiêu thụ khỏi preview nguồn và cổng quyền lưu, không dùng filter nhận thay bảo vệ dữ liệu.
5. Tính tuổi nguồn và phân biệt chấp nhận số hiện hành với tái lập hồ sơ NOV_CLOSE/S1.
6. Lập quyết định chọn hướng có điều kiện, kèm ngoại lệ, bằng chứng chưa có và kế hoạch thay đổi/ngừng chia sẻ.

Một space đã có số doanh thu đúng, space khác cần dùng lại, và nhóm dự án đề nghị “share bảng đó sang là xong”. Quyết định này còn thiếu ba điều: **đang chia sẻ đối tượng nào, người nhận được thấy dòng nào và số liệu phải mới tới thời điểm nào**. Cùng một nguồn có thể phục vụ báo cáo đang cập nhật và hồ sơ khóa sổ, nhưng hai mục đích ấy không có cùng hợp đồng thời gian.

Bài này nằm trong chương **Không gian Datasphere** của SAP Data Analytics. Trọng tâm là lựa chọn đường dùng lại dữ liệu giữa các space, rồi chứng minh đường đó giữ được khóa chứng từ, số tiền, ngữ nghĩa và phạm vi được phép. Đây không phải bài hướng dẫn cấp quyền, dựng connection hoặc sao chép toàn bộ kiến trúc Datasphere.

Toàn bộ space, đối tượng, người dùng, chứng từ và thời gian trong ví dụ là **giả lập**. Không có tenant được kết nối, thao tác Share, Deploy, Persist, Replicate hay thay đổi quyền nào được thực hiện. Các kết quả số là kỳ vọng tính từ fixture công bố; chương trình ở cuối bài chỉ xử lý hằng số trong bộ nhớ, không gọi SAP hoặc dịch vụ bên ngoài.

## 1. Chốt sản phẩm mà space nhận thực sự cần

### 1.1. Bốn câu hỏi trước khi chọn cơ chế

Một yêu cầu chia sẻ đủ rõ phải trả lời được:

1. **Tái sử dụng cái gì?** Định nghĩa của một view, đầu ra đang được tính, bản dữ liệu đã lưu tại một mốc hay bộ mô hình để triển khai ở nơi khác?
2. **Ai được đọc cái gì?** Modeler ở space nhận, người tiêu thụ ngoài space, tài khoản chạy tác vụ và chủ dữ liệu có thể có phạm vi khác nhau.
3. **Đúng ở thời điểm nào?** Cùng phiên bản định nghĩa chưa chứng minh cùng snapshot dữ liệu. Một truy vấn mới có thể vẫn đọc bản nguồn đã cũ.
4. **Ai chịu trách nhiệm khi đổi?** Chủ đối tượng nguồn phải biết những sản phẩm nào đang dùng lại; chủ sản phẩm nhận phải biết cách nhận diện thay đổi, lỗi và ngoại lệ.

Nếu một trong bốn câu chưa có câu trả lời, lựa chọn đúng là giữ một điểm **chưa xác minh**, không tự lấy quyền rộng hơn hay thay bảng nguồn khác cho tiện. Trong dự án thật, phần chưa rõ được chuyển tới chủ dữ liệu hoặc người quản trị có trách nhiệm, không giải quyết bằng một kết quả tổng tình cờ khớp.

### 1.2. Hai hợp đồng có cùng số nhưng khác sản phẩm

| Nhu cầu của space nhận | Điều cần giữ | Cách kết luận không hợp lệ |
|---|---|---|
| Phân tích doanh thu đang cập nhật | Đúng phiên bản logic, độ mới chấp nhận được, quyền theo người đọc | Có nút Share nên luôn là thời gian thực |
| Hồ sơ kỳ đã chốt | Đúng phiên bản dữ liệu được phê duyệt và khả năng tái lập | Kết quả hôm nay khớp nên tháng sau vẫn tái lập được |
| Làm giàu chứng từ bằng tên sản phẩm | Giữ khóa fact và đúng một mô tả trong ngôn ngữ đã chọn | Tên hiện đủ là phép ghép đã đúng |
| Xây báo cáo tổng hợp cho audience hẹp | Đúng tập nhóm, số đo và mức chi tiết được duyệt | Đã bỏ cột công ty nên không cần kiểm phạm vi |
| Chuyển mô hình sang tenant khác | Định nghĩa, dependencies và quy trình transport tương ứng | Share trong một tenant thay cho transport liên tenant |

Trong bài, quyết định được lập ở mức **đường dữ liệu**, không phải chỉ ở mức tên space. Cùng space nhận có thể dùng một view tham chiếu cho báo cáo hiện hành và một sản phẩm chốt riêng cho kiểm toán nội bộ. Chỉ được làm như vậy khi cả hai hợp đồng, audience và quyền lưu bản sao đã được phê duyệt.

## 2. Phân biệt chia sẻ tham chiếu, lưu dữ liệu và vận chuyển định nghĩa

### 2.1. Share giữa các space không phải tạo bản sao độc lập

SAP mô tả sharing giữa các space là một **tham chiếu một chiều**: bên nhận dùng đối tượng được chia sẻ làm nguồn, không sửa chính đối tượng gốc từ space nhận. Bên nhận có thể xây view của mình phía trên đối tượng đó. Căn cứ sản phẩm: [Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74).

Hệ quả thiết kế của bài: chia sẻ `V_DOC_V1` từ space nguồn không có nghĩa space nhận đã giữ một bản `V_DOC_V1` không đổi mãi mãi. Nếu cần tái lập số liệu tại S1, hồ sơ phải chỉ ra dữ liệu S1 được giữ ở đâu theo thiết kế được duyệt. Việc đặt hậu tố `V1` trong tên chỉ là quy ước hợp đồng của ví dụ, không tự khóa dữ liệu hoặc tạo tính năng versioning mới.

Cũng không suy ra việc chia sẻ view đồng nghĩa mọi dữ liệu phía dưới đều không lưu. View nguồn có thể dựa vào bảng đã nạp, dữ liệu remote hoặc lớp đã lưu kết quả. Câu hỏi “có bản sao vật lý không?” phải lần theo cả đường nguồn đến tiêu thụ, không trả lời bằng một biểu tượng share.

### 2.2. Lưu kết quả là một quyết định riêng

SAP phân biệt local table, remote table và các loại flow/view. [Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md) giải thích việc persist lưu kết quả view và có thể cần bộ nhớ cho kết quả trung gian. Vì vậy, yêu cầu “chạy nhanh hơn” còn cần bằng chứng về tải, dung lượng và lịch nạp; không tự chuyển nó thành “sao chép mọi thứ sang space nhận”.

Trong tình huống học tập, **bản chốt được quản trị** là tên gọi một yêu cầu sản phẩm: có mốc dữ liệu, phiên bản, chủ sở hữu, quyền truy cập và chính sách giữ lại. Nó không phải tên một tùy chọn SAP, cũng không phải chỉ dẫn rằng mọi view bảo vệ đều được phép ghi thành bảng ở space nhận.

| Phương án | Cái được dùng lại hoặc lưu | Trách nhiệm mới cần chứng minh |
|---|---|---|
| Dùng shared view | Đầu ra của đối tượng nguồn qua tham chiếu | Availability của nguồn, snapshot thực đọc, dependencies, phạm vi quyền |
| Tạo view nhận trên shared view | Logic nhận cộng thêm lên một hợp đồng nguồn | Không phá grain, không nhân dòng khi join, không làm sai số đo |
| Lưu dữ liệu theo thiết kế được duyệt | Một trạng thái dữ liệu cần quản trị riêng | Đường nạp hỗ trợ, quyền lưu, lịch, kiểm đầy đủ, bảo vệ bản lưu, retention |
| Đóng gói hoặc CSN để triển khai định nghĩa | Nội dung mô hình theo quy trình phù hợp | Dependency, cấu hình môi trường, triển khai và nạp dữ liệu riêng |

Hàng cuối không tạo một snapshot doanh thu chỉ vì đã chuyển định nghĩa. [Importing Objects from a CSN/JSON File](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Creating-Finding-Sharing-Objects/importing-objects-from-a-csn-json-file-23599e6.md) mô tả nhập đối tượng và dependencies, đồng thời nêu đối tượng nhập không tự được deploy. Đây là một luồng khác với dùng lại nguồn đang chia sẻ.

### 2.3. Đừng dùng persistence để lách ranh giới bảo vệ

Vị trí DAC ảnh hưởng khả năng persist. Tài liệu [Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md) phân biệt view có DAC của chính nó với view tiêu thụ nguồn đã có DAC; trường hợp sau có giới hạn không thể persist. Không được gom hai trường hợp thành “có DAC thì luôn persist được” hoặc “cứ bỏ DAC ở dưới là được”.

Nếu phương án kỹ thuật không đáp ứng bảo vệ và hiệu năng cùng lúc, ghi **chưa đạt thiết kế**. Chủ dữ liệu và quản trị viên cần xem lại lớp xử lý theo quy trình được duyệt. Bài không cung cấp thao tác di chuyển, gỡ hoặc vượt DAC để lấy dữ liệu rồi áp lại ở nơi khác.

## 3. Viết hợp đồng chia sẻ trước khi cho phép dùng lại

### 3.1. Hợp đồng tối thiểu của một đường dữ liệu

Hợp đồng không cần dài, nhưng phải đủ để phân biệt hai kết quả tưởng giống nhau. Mẫu sau là thiết kế của bài, không phải định dạng chuẩn do SAP cung cấp:

| Nhóm thông tin | Nội dung phải chốt | Bằng chứng dùng để kiểm |
|---|---|---|
| Định danh | Tenant giả lập, source space, object ID, loại object, target space | Manifest đúng đường nguồn–nhận |
| Chủ sở hữu | Chủ dữ liệu nghiệp vụ, chủ kỹ thuật nguồn, chủ sản phẩm nhận | Người xử lý thay đổi và ngoại lệ được nêu tên vai trò |
| Hợp đồng logic | Phiên bản, grain, khóa dòng/chứng từ, cột và kiểu | Schema và phép kiểm tập khóa |
| Hợp đồng số đo | Amount nào, cost nào, dấu, currency, quy tắc tỷ lệ | Tính lại từ dòng, không chỉ nhãn measure |
| Phạm vi | Công ty, năm/kỳ, ledger, trạng thái và snapshot | Bộ lọc và kết quả kỳ vọng độc lập |
| Danh tính | Persona được duyệt, identity thực đọc theo đường dùng | Ma trận allow/deny và kiểm quan sát thích hợp |
| Dependency | Dimension, text, hierarchy, ngôn ngữ, key date, chính sách liên quan | Danh mục yêu cầu và bằng chứng mức dùng thực tế |
| Độ mới | Mốc nguồn, mốc nạp được chấp nhận nếu có, giờ quan sát | Tuổi nguồn và trạng thái dữ liệu |
| Bản lưu | Có được lưu hay không, mục đích, nơi giữ, retention | Phê duyệt và manifest bản lưu riêng |
| Thay đổi | Tương thích, thông báo, thời gian chuyển và điều kiện ngừng | Phân tích ảnh hưởng cùng ca hồi quy |

Không đưa mật khẩu, token, endpoint nhạy cảm hoặc toàn bộ log vào hợp đồng. Với dự án thật, dùng tham chiếu cấu hình được quản lý. Tính tái lập đến từ định danh, tham số và bằng chứng đúng phạm vi, không phải từ việc gom mọi thông tin vào một tệp dễ chia sẻ.

### 3.2. Schema tương thích chưa chắc ngữ nghĩa tương thích

Giả sử `NET_AMOUNT` vẫn là một số thập phân, nhưng nguồn đổi từ tiền giao dịch sang tiền báo cáo. Một chương trình kiểm tên cột có thể vẫn đạt; hồ sơ nghiệm thu phải từ chối vì ý nghĩa và currency đã đổi. Tương tự, bỏ trạng thái `POSTED` khỏi logic mà không đổi schema có thể làm doanh thu tăng dù giao diện không báo lỗi.

Bốn thay đổi cần phân loại riêng:

- **Cấu trúc:** thêm/bớt/đổi tên cột, kiểu, khóa hoặc semantic usage.
- **Ngữ nghĩa:** đổi phép tính, loại tiền, quy tắc dấu, grain hoặc bộ lọc bắt buộc.
- **Thời gian:** đổi lịch nạp, snapshot, cách xác định mốc nguồn hoặc chính sách chốt.
- **Bảo vệ:** đổi phạm vi identity, chính sách hàng/cột, mục đích và nơi giữ bản sao.

Tên cột không đổi chỉ hỗ trợ một phần câu hỏi thứ nhất. Đối với các thay đổi còn lại, cần bộ số, ca nghiệp vụ và persona đã chốt. Không dùng trạng thái kỹ thuật của đối tượng thay cho chấp nhận sản phẩm dữ liệu.

### 3.3. Hai phiên bản không được cộng dồn

Nếu nguồn có `V_DOC_V1` và `V_DOC_V2`, bên nhận phải biết báo cáo nào dùng phiên bản nào. Trong giai đoạn đối chiếu có thể tính song song trên cùng fixture, nhưng không union hai phiên bản rồi cộng thành một báo cáo. Cùng khóa chứng từ hiện hai lần không tự trở thành hai giao dịch hợp lệ.

Trong ví dụ, V1 và V2 là phiên bản hợp đồng tự đặt. Cơ chế release state và lịch sử đối tượng của SAP phải được xem theo tài liệu phù hợp, nhưng chúng không tự quản lý đầy đủ việc phê duyệt dữ liệu S1/S2 của bài. Một phiên bản định nghĩa có thể đọc nhiều mốc dữ liệu; một mốc dữ liệu cũng có thể được hai phiên bản định nghĩa xử lý khác nhau.

## 4. Bảo vệ theo đúng đường nguồn, space nhận và tiêu thụ

### 4.1. Chia sẻ object không phải phê duyệt mọi audience

SAP Help mô tả việc cho space khác dùng entity và yêu cầu xem xét các entity liên quan như text hoặc hierarchy trong [Sharing Entities and Task Chains to Other Spaces](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/64b318f8afd74bb78467cf56eb44294f.html?locale=en-US). Bài chọn **view đã có hợp đồng và bảo vệ phù hợp**, không chia sẻ bảng thô chứa phạm vi rộng rồi trông chờ người nhận tự lọc đúng.

Trong bài có ba tầng câu hỏi:

| Tầng | Câu hỏi phải trả lời | Điều không được suy ra |
|---|---|---|
| Space nguồn | Ai được mô hình hóa và quản trị dữ liệu nguồn? | Một tài khoản thiết kế thành công đại diện cho mọi người xem |
| Space nhận | Object được chia sẻ nào được dùng, dưới identity nào? | Là thành viên space nhận thì đương nhiên thấy mọi công ty |
| Công cụ tiêu thụ | Danh tính hiệu lực, object và snapshot nào được dùng? | Prompt hoặc slicer giới hạn công ty chính là kiểm soát quyền |

DAC là kiểm soát dòng, không phải cách đổi grain của số đo. Tài liệu [Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3) nêu việc áp DAC lên view hoặc analytic model và thực thi khi chia sẻ ra space khác hoặc tiêu thụ ngoài space. Vì vậy, bài yêu cầu kiểm đúng đường và persona, không dùng preview ở space nguồn để thay kết quả space nhận.

### 4.2. Ranh giới nguồn là lý do tổ chức quyền tối thiểu

[SAP Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md) lưu ý giới hạn bảo vệ khi view vẫn ở space nguồn. Hệ quả phòng thủ: không cấp người chỉ cần báo cáo quyền mô hình hóa ở space nguồn; đánh giá riêng người có thể đọc hoặc thay thiết kế nguồn.

Ma trận ví dụ dưới đây là **chính sách giả lập**, không phải ánh xạ tự động một tên vai trò SAP:

| Persona | Nhu cầu được duyệt | Phạm vi dữ liệu của ca chính | Điều bị cấm theo hợp đồng |
|---|---|---|---|
| U_A | Phân tích tại `SP_SALES` | A100, năm 2026, kỳ 011, ledger 0L, POSTED | B200/C300; dữ liệu raw; thay nguồn hoặc quyền |
| U_AB | Đối soát tại `SP_FIN` | A100 và B200, cùng điều kiện kỳ | C300; dùng kết quả rộng chia cho U_A |
| U_NONE | Không được đọc sản phẩm chứng từ | Không có khóa dữ liệu | Nhận bản chi tiết hoặc bản tổng hợp từ sản phẩm này |
| Chủ kỹ thuật nguồn | Duy trì hợp đồng được phê duyệt | Theo trách nhiệm riêng đã xác nhận | Dùng quyền kỹ thuật làm bằng chứng thay cho U_A/U_AB |

Nếu một tác vụ chạy bằng danh tính dịch vụ, phải xác nhận riêng danh tính và phạm vi của nó. Không giả định tác vụ dùng identity của người mở báo cáo. Nếu chưa có căn cứ cho đúng đường lưu hoặc tiêu thụ, giữ phần đó **chưa xác minh**, không mô phỏng một câu `WHERE COMPANY = 'A100'` rồi gọi đó là DAC đã hoạt động.

### 4.3. Hạn chế bản sao và bằng chứng khi có ngoại lệ

Một bản dữ liệu đã lưu có vòng đời riêng. Thu hồi shared object không chứng minh đã xóa được mọi bản xuất, bản lưu hoặc báo cáo nhập dữ liệu trước đó. Trong ca thật, danh mục sản phẩm nhận cần ghi cả hiện vật được quản lý và chủ xử lý khi ngừng quyền. Đây là yêu cầu quản trị của tình huống, không phải khẳng định một lệnh Unshare của SAP có thể thu hồi mọi nơi.

Khi phát hiện dòng ngoài phạm vi, dừng phân phối và giữ bằng chứng tối thiểu theo quy trình được phép. Không tiếp tục đọc rộng để đo mức lộ, không tự dò dữ liệu ẩn và không gửi cả tập dữ liệu cho nhiều người để hỏi. Các ca bên dưới chỉ dùng hằng số giả lập nhằm học cách nhận diện vấn đề.

## 5. Sản phẩm mẫu: hai space dùng chung một nguồn chứng từ

### 5.1. Đầu bài và lựa chọn cần đưa ra

Nguồn giả lập `SP_CORE` quản lý các dòng chứng từ và bộ số được nghiệp vụ xác nhận. Hai nhóm nhận có yêu cầu khác nhau:

- `SP_SALES` cần báo cáo hiện hành cho U_A, độ cũ của mốc nguồn không quá **15 phút** tại giờ quan sát, drill-down được tới khóa dòng.
- `SP_FIN` cần U_AB đối soát cùng nguồn và giữ được một hồ sơ chốt **NOV_CLOSE/S1** đã duyệt. Hồ sơ chốt không tự đổi theo sửa chữa S2.
- Cả hai phải giữ riêng USD/EUR, số âm và dòng 0, không thay phạm vi quyền để hai báo cáo có cùng tổng.

15 phút là ngưỡng của bài. SAP không được giả định cam kết con số này; cơ chế nạp, lịch và khả năng kỹ thuật thực phải được đánh giá độc lập. Kết quả tính trong bài chỉ giúp lập quyết định, chưa phải chứng nhận một tenant vận hành đáp ứng ngưỡng.

Sơ đồ mô tả hai hợp đồng, không phải lịch thực thi hay mô hình quyền đã triển khai:

```mermaid
flowchart TD
    A["SP_CORE: chứng từ tổng hợp và chủ dữ liệu"] --> B["Hợp đồng V1: khóa, phạm vi, tiền tệ và số đo"]
    B --> C["View nguồn bảo vệ đã được duyệt"]
    C --> D["Tham chiếu sang SP_SALES"]
    C --> E["Tham chiếu sang SP_FIN để đối soát hiện hành"]
    D --> F["U_A: kiểm khóa và độ mới"]
    E --> G["U_AB: kiểm hai công ty theo cùng mốc"]
    B --> H["Yêu cầu sản phẩm chốt NOV_CLOSE/S1 riêng"]
    H --> I["Đánh giá đường lưu được hỗ trợ và quyền lưu"]
    I --> J["Manifest, số kiểm soát và bảo vệ bản chốt"]
    F --> K{"Đủ bằng chứng cho đúng hợp đồng?"}
    G --> K
    J --> K
    K -->|Chưa| L["Giữ ngoại lệ, chưa bàn giao"]
    K -->|Đủ| M["Chấp nhận có giới hạn cho đường đã kiểm"]
```

### 5.2. Hợp đồng V1 và grain

Mọi dòng thuộc hệ nguồn giả lập `SYN_ERP`, client `100`; snapshot được chọn riêng. Khóa dòng đầy đủ trong fixture là `(SOURCE_ID, CLIENT_ID, COMPANY, FISCAL_YEAR, LEDGER, DOCUMENT, ITEM)`. `LINE_ID` là mã tiện đọc duy nhất trong mỗi snapshot của bài, không phải khẳng định một trường chuẩn SAP.

Khóa chứng từ bỏ `ITEM` nhưng giữ các thành phần phạm vi còn lại. Không đếm riêng `DOCUMENT` trên nhiều công ty/năm rồi gọi đó là số chứng từ. Đầu ra chi tiết của V1 giữ một dòng trên mỗi khóa nguồn hợp lệ; đầu ra tổng hợp có grain nhóm riêng và không thể so số dòng nhóm với số dòng chứng từ.

| Thành phần | Giá trị của lượt chính |
|---|---|
| SOURCE_ID / CLIENT_ID | SYN_ERP / 100 |
| FISCAL_YEAR / PERIOD / LEDGER | 2026 / 011 / 0L |
| STATE | POSTED |
| U_A | COMPANY trong tập {A100} |
| U_AB | COMPANY trong tập {A100, B200} |
| Số đo | NET và COST là tiền giao dịch có dấu; MARGIN = NET − COST |
| Tổng tiền | Tách theo CURRENCY; không quy đổi trong fixture |
| Tỷ lệ nếu dùng | SUM(MARGIN) / SUM(NET), chỉ trong cùng currency; mẫu 0 thì chưa xác định |
| S1 / mốc nguồn | 2026-12-17T09:00:00+07:00 |
| S2 / mốc nguồn | 2026-12-17T09:20:00+07:00 |
| Giờ quan sát hiện hành | 2026-12-17T09:30:00+07:00 |

Khoảng kỳ là một thuộc tính của chứng từ, không suy ra bằng tháng của `SOURCE_AS_OF`. Kỳ tài chính 011 có thể được sửa hoặc tải trong tháng 12; không lấy ngày chạy làm điều kiện thay năm/kỳ tài chính của bài.

### 5.3. Dữ liệu nguồn S1

Các số là số nguyên tiền của fixture, không có phép quy đổi hay làm tròn. Tất cả dòng bên dưới cùng `SNAPSHOT=S1` và mốc nguồn S1. Các trường nằm trong bảng phải được giữ để người học tự xác định dòng ngoài phạm vi.

| LINE_ID | COMPANY | YEAR | PERIOD | LEDGER | STATE | DOCUMENT | ITEM | PRODUCT | CCY | NET | COST |
|---|---|---:|---|---|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 011 | 0L | POSTED | D001 | 10 | P1 | USD | 1000 | 600 |
| L02 | A100 | 2026 | 011 | 0L | POSTED | D001 | 20 | P2 | USD | 200 | 120 |
| L03 | A100 | 2026 | 011 | 0L | POSTED | D002 | 10 | P1 | USD | -100 | -60 |
| L04 | A100 | 2026 | 011 | 0L | POSTED | D003 | 10 | P3 | USD | 0 | 0 |
| L05 | A100 | 2026 | 011 | 0L | POSTED | D004 | 10 | P2 | EUR | 300 | 180 |
| L06 | A100 | 2026 | 011 | 0L | POSTED | D005 | 10 | P9 | USD | 50 | 30 |
| L07 | B200 | 2026 | 011 | 0L | POSTED | D006 | 10 | P1 | USD | 800 | 500 |
| L08 | B200 | 2026 | 011 | 0L | POSTED | D007 | 10 | P2 | USD | -200 | -120 |
| L09 | B200 | 2026 | 011 | 0L | POSTED | D008 | 10 | P3 | EUR | 100 | 60 |
| L10 | C300 | 2026 | 011 | 0L | POSTED | D009 | 10 | P1 | USD | 900 | 500 |
| L11 | A100 | 2026 | 012 | 0L | POSTED | D010 | 10 | P1 | USD | 400 | 240 |
| L12 | A100 | 2026 | 011 | 0L | DRAFT | D011 | 10 | P1 | USD | 500 | 300 |
| L13 | A100 | 2025 | 011 | 0L | POSTED | D012 | 10 | P1 | USD | 80 | 48 |
| L14 | A100 | 2026 | 011 | 2L | POSTED | D013 | 10 | P1 | USD | 70 | 42 |

L10 bị loại theo công ty; L11–L14 bị loại theo kỳ, trạng thái, năm, ledger tương ứng. Không diễn giải các điều kiện nghiệp vụ này thành bằng chứng rằng DAC đã giới hạn mọi thuộc tính ấy. Quyền công ty và lựa chọn năm/kỳ là hai phần kiểm riêng trong hợp đồng.

Bảng tên sản phẩm dùng cho ca làm giàu độc lập:

| PRODUCT | LANG | PRODUCT_TEXT |
|---|---|---|
| P1 | vi | Thiết bị |
| P1 | en | Equipment |
| P2 | vi | Dịch vụ |
| P2 | en | Service |
| P3 | vi | Phụ kiện |
| P3 | en | Accessory |

P9 cố ý không có mô tả. Hợp đồng làm giàu dùng ngôn ngữ `vi`, giữ dòng fact không khớp cùng trạng thái thiếu tên. Không đổi sang inner join chỉ để màn hình không còn ô trống.

### 5.4. Bộ số S1 phải nhận được

| Persona | Tập khóa LINE_ID | Dòng | Chứng từ phân biệt |
|---|---|---:|---:|
| U_A | L01–L06 | 6 | 5 |
| U_AB | L01–L09 | 9 | 8 |
| U_NONE | Không có khóa | 0 | 0 |

| Persona | CCY | Dòng | Chứng từ | NET | COST | MARGIN | Tổng trị tuyệt đối NET |
|---|---|---:|---:|---:|---:|---:|---:|
| U_A | USD | 5 | 4 | 1150 | 690 | 460 | 1350 |
| U_A | EUR | 1 | 1 | 300 | 180 | 120 | 300 |
| U_AB | USD | 7 | 6 | 1750 | 1070 | 680 | 2350 |
| U_AB | EUR | 2 | 2 | 400 | 240 | 160 | 400 |

Số chứng từ trong hai nhóm currency cộng lại bằng số chứng từ toàn phạm vi **trong fixture này** vì không có chứng từ nhiều currency. Đó không phải quy tắc tổng quát để cộng distinct. Nếu hợp đồng nguồn cho phép một chứng từ góp vào nhiều nhóm, phải đếm hợp tập khóa thay vì cộng các số đếm nhóm.

U_A/USD: `1000 + 200 − 100 + 0 + 50 = 1150`; COST là `600 + 120 − 60 + 0 + 30 = 690`. Phần B200 thêm `800 − 200 = 600 USD` và `100 EUR`. Không tạo “tổng tiền 2150” từ 1750 USD và 400 EUR.

### 5.5. S2 thay đổi có chủ đích, không phải append S1

S2 là **ảnh chụp thay thế** trong bài. Từ S1:

- L02 đổi NET/COST từ 200/120 thành 250/150, các thuộc tính khóa giữ nguyên.
- Thêm L15: A100/2026/011/0L/POSTED, D014/10, P2, USD, NET=150, COST=90.
- Thêm L16: B200/2026/011/0L/POSTED, D015/10, P3, EUR, NET=-20, COST=-12.
- Mọi dòng S2 mang cùng nhãn S2 và mốc nguồn 09:20; các dòng khác giữ giá trị.

| Persona | Dòng / chứng từ S2 | CCY | Dòng theo CCY | NET | COST | MARGIN |
|---|---|---|---:|---:|---:|---:|
| U_A | 7 / 6 | USD | 6 | 1350 | 810 | 540 |
| U_A | 7 / 6 | EUR | 1 | 300 | 180 | 120 |
| U_AB | 11 / 10 | USD | 8 | 1950 | 1190 | 760 |
| U_AB | 11 / 10 | EUR | 3 | 380 | 228 | 152 |

Không nối S1 và S2 rồi `SUM` để tạo hiện hành. Với U_A, append hai snapshot tạo 13 dòng nhưng chỉ 7 khóa nghiệp vụ; USD thành 2500 thay vì 1350. Đếm `DISTINCT LINE_ID` có thể vẫn bằng 7, nên phải kiểm tần suất khóa và snapshot, không chỉ số khóa phân biệt.

### 5.6. Quyết định ba phương án

| Phương án | Hiện hành tại 09:30 | Tái lập NOV_CLOSE/S1 | Kết luận của bài |
|---|---|---|---|
| A. Dùng shared protected view theo hợp đồng V1 | Là ứng viên nếu chứng minh đầu ra thực đọc S2 và đúng identity | Không tự chứng minh giữ S1 | Ưu tiên đánh giá cho SP_SALES; không gọi là snapshot archive |
| B. Tạo bản chốt được quản trị theo đường kỹ thuật đã duyệt | Không gọi S1 là hiện hành; có cổng thời gian riêng | Phù hợp về yêu cầu nếu lưu đúng S1 và kiểm được toàn vẹn/quyền | Yêu cầu thiết kế riêng cho SP_FIN, chưa xác nhận runtime |
| C. Chia sẻ raw table hoặc chuyển định nghĩa rồi tự hiểu là snapshot | Không chứng minh đúng scope/logic/mốc | Không chứng minh có dữ liệu S1 được giữ | Loại khỏi hợp đồng hiện tại, không chữa bằng slicer |

Bốn lý do thiết kế quan trọng:

1. **Một hợp đồng nguồn cho logic hiện hành:** tránh để hai space tự phát minh hai định nghĩa NET_DOC. Bên nhận được thêm chiều hoặc trình bày nhưng phải giữ số kiểm soát và điều kiện nguồn của hợp đồng.
2. **Tách hiện hành khỏi kỳ chốt:** S2/U_A phải thành 1350 USD, còn NOV_CLOSE/S1 vẫn là 1150 USD. Cả hai có thể đúng, nếu nhãn, mốc và mục đích không bị đánh tráo.
3. **Không chuyển trách nhiệm bảo vệ cho filter nhận:** U_A không được thấy B200 dù bỏ lựa chọn công ty trên báo cáo. Kết quả giới hạn bằng fixture chỉ là oracle, chưa phải test DAC thật.
4. **Không lưu phía nhận như một mặc định hiệu năng:** persistence có ràng buộc sản phẩm và tạo trách nhiệm bản sao. Chỉ cân nhắc đường hỗ trợ, quyền lưu và bảo vệ đã được duyệt; không gỡ kiểm soát để đạt kỹ thuật.

Ngoại lệ mở: P9 chưa có tên tiếng Việt; đường runtime và các identity chưa được thực thi; cơ chế giữ S1 chưa triển khai. Vì vậy, kết luận đầy đủ là **chọn hướng thiết kế để kiểm chứng**, không phải “hai space đã được chia sẻ và nghiệm thu”.

### 5.7. Gói đầu ra và tiêu chí chấp nhận đầu-cuối

Sản phẩm của case là một gói thiết kế gồm hợp đồng V1 ở mục 5.2, fixture và các bảng kỳ vọng S1/S2 ở mục 5.3–5.5, quyết định phương án A/B/C cùng bốn lý do ở mục 5.6, manifest ở mục 6.1 và hồ sơ kết luận đã điền ở mục 9.3. Oracle mục 8 giúp kiểm phần tính toán của gói; nó không triển khai Share, persistence hay DAC. Các bên có thể dùng cùng gói để thu kết quả thực trong sandbox được phép, nhưng phải ghi riêng phần runtime chưa chạy.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| Hợp đồng hiện hành SP_SALES/U_A, S2 và giờ xem 09:30+07 | So khóa/số tiền với oracle rồi tính tuổi từ mốc 09:20+07 | Đúng L01–L06/L15, 7 dòng/6 chứng từ; USD 1350/810/540 và EUR 300/180/120; tuổi 10 phút. Chỉ qua cửa tính toán, chưa ghi runtime đạt khi thiếu bằng chứng danh tính/đường đọc |
| Sản phẩm NOV_CLOSE/S1 của SP_FIN, audience U_AB đã duyệt | Kiểm phiên bản chốt, phạm vi và khả năng tái lập S1 | Đúng 9 dòng/8 chứng từ; USD 1750/1070/680 và EUR 400/240/160. Không đổi bản chốt sang S2; nếu chưa có đường giữ S1 được duyệt thì yêu cầu tái lập vẫn chưa được chứng minh |
| U_A/S1 làm giàu text vi, trong đó P9 chưa có mô tả | Kiểm số lần khớp và khóa hai chiều trước/sau left join | Giữ 6 dòng/5 chứng từ, USD 1150/EUR 300; L06/P9 còn nguyên với cờ thiếu tên. Có thể nhận phần giữ fact theo hợp đồng nhưng chưa nhận yêu cầu mọi dòng có mô tả |
| Phương án nhận cần persist một view có nguồn đã được DAC bảo vệ và gặp giới hạn của loại đối tượng đang xét | Đối chiếu capability, quyền lưu và điều kiện bảo vệ trước quyết định kỹ thuật | Giữ trạng thái thiết kế chưa đạt/chưa xác minh và chuyển chủ có thẩm quyền; không gỡ DAC, đổi sang raw table hay ghi bản rộng để vượt cổng. Các bộ số khớp không tự phê duyệt đường lưu |

Mỗi hàng là một ca riêng, không cộng kết quả giữa hai persona hoặc hai snapshot. Nếu khóa thiếu/trùng, amount chưa biết, danh tính chưa xác nhận hoặc mốc nguồn bất nhất, giữ ngoại lệ ở đúng cổng và chưa nhận toàn bộ sản phẩm. Quyết định chọn hướng A/B trong bài không phải biên bản chia sẻ dữ liệu đã hoàn thành.

## 6. Kiểm chứng dependencies và phép biến đổi tại space nhận

### 6.1. Có dữ liệu fact chưa đủ có ngữ nghĩa sử dụng được

Trong case, space nhận cần tối thiểu hợp đồng fact và dữ liệu tên `vi` ở đường được cho phép. Nếu sản phẩm còn dùng hierarchy, value help hoặc dimension association, danh mục cần ghi rõ object liên quan và phiên bản/ngày tham chiếu. Không tự cho rằng share fact đã cho phép đọc mọi dependency hoặc đưa người nhận vào space nguồn để bù phần thiếu.

Bảng manifest ví dụ:

| Thành phần hợp đồng | Chủ trách nhiệm | Vai trò trong SP_SALES | Phép kiểm kỳ vọng |
|---|---|---|---|
| V_DOC_V1 | Chủ kỹ thuật SP_CORE | Nguồn chi tiết đúng scope và số đo | Tập L01–L06/S1 hoặc 7 khóa/S2 theo ca |
| Tên sản phẩm vi | Chủ master data | Làm giàu tên, không đổi amount | Mỗi P1/P2/P3 một dòng vi; P9 còn ngoại lệ |
| Chính sách A100 của U_A | Chủ dữ liệu và đầu mối bảo mật | Giới hạn đường đọc được duyệt | Không có khóa B200/C300 trong ca U_A |
| Schema và semantics V1 | Chủ sản phẩm nguồn | Giữ NET/COST cùng CURRENCY và grain | So schema lẫn bộ số, không chỉ metadata |
| Marker mốc dữ liệu | Chủ vận hành nguồn | Gắn output với S1/S2 | Không lấy giờ truy vấn làm SOURCE_AS_OF |
| Lịch và trạng thái nhận | Chủ SP_SALES | Chỉ công bố khi qua cổng | Bằng chứng nguồn, nội dung và độ mới tách biệt |

Đây là manifest yêu cầu, không khẳng định từng dòng là một object được share trực tiếp bằng cùng một cơ chế. Chính sách quyền, hợp đồng và bằng chứng vận hành có thể được quản lý ngoài đối tượng dữ liệu. Phân biệt rõ tránh biến một danh mục quản trị thành danh sách thao tác SAP không được hỗ trợ.

### 6.2. Ca thiếu ngôn ngữ làm nhân dòng

Lấy riêng U_A/S1, left join bảng tên chỉ bằng PRODUCT mà quên LANG:

- L01–L05 đều khớp hai ngôn ngữ, tạo 10 dòng.
- L06/P9 không khớp nhưng left join vẫn giữ một dòng.
- Đầu ra thành **11 dòng**, USD NET=2250, COST=1350; EUR NET=600, COST=360.
- `COUNT(DISTINCT LINE_ID)` vẫn là 6, nên phép đếm khóa phân biệt không phát hiện mọi bản sao.

Sau khi dùng đúng một mô tả `vi` cho mỗi sản phẩm theo fixture, đầu ra còn 6 dòng và bộ tiền trở về bảng chuẩn. P9 giữ tên chưa biết và cờ thiếu mô tả. Nếu dữ liệu tên thực có hai dòng cùng PRODUCT/LANG, lọc ngôn ngữ chưa đủ; cần xác nhận grain/hiệu lực và xử lý ngoại lệ, không chọn `MIN` tùy ý.

Nếu đổi thành inner join để giấu P9, chỉ còn 5 dòng/4 chứng từ, USD=1100 thay vì 1150. Đây là thay hợp đồng giữ fact, không phải lỗi do cơ chế share. Bài yêu cầu xác định điểm thay đổi đầu tiên ở đường nguồn–nhận trước khi quy trách nhiệm.

### 6.3. Tổng bằng nhau vẫn có thể sai theo khóa

Ba biến thể sau độc lập, mỗi biến thể bắt đầu từ U_A/S1 gốc:

| Biến thể | Điều thay đổi | Tổng USD | Vì sao không đạt |
|---|---|---:|---|
| Mất dòng 0 | Bỏ L04 | 1150 | Chỉ 5 dòng/4 chứng từ; thiếu khóa hợp lệ |
| Bù trừ tiền | L01 NET giảm 25, L02 NET tăng 25 | 1150 | Hai giá trị sai; tổng abs delta bằng 50 USD |
| Lặp khóa 0 | Thêm một bản L04 | 1150 | 7 dòng nhưng 6 khóa; số lần xuất hiện không đúng |

Không dùng tiền để khử trùng. L04 bằng 0 vẫn là một dòng nguồn; L01 và một giao dịch khác có thể hợp lệ cùng số tiền. Một phép `SUM(DISTINCT NET)` không phải kiểm soát khóa chứng từ.

Đối chiếu chi tiết chỉ hợp lệ khi hai phía cùng grain và khóa duy nhất. Nếu một phía đã tổng hợp theo sản phẩm, không join nó như một bảng dòng để tính delta. Khi đó phải có nhánh kiểm nhóm phù hợp và bằng chứng truy vết chi tiết được duyệt, hoặc ghi giới hạn chưa thể kết luận theo khóa.

## 7. Độ mới, tính nhất quán và khả năng tái lập

### 7.1. Share không tạo SLA của dữ liệu nguồn

Tại 09:30, nguồn S1 có tuổi 30 phút, nguồn S2 có tuổi 10 phút. Với ngưỡng 15 phút của SP_SALES:

| Bản thực đọc | Tuổi nguồn | Nội dung có thể đúng theo bản đó? | Kết luận hiện hành |
|---|---:|---|---|
| S1, đúng đủ khóa và số S1 | 30 phút | Có | Không đạt độ mới của hợp đồng hiện hành |
| S2, đúng đủ khóa và số S2 | 10 phút | Có | Qua phần tính toán độ mới; runtime vẫn chưa chạy |
| Không có marker đáng tin | Không biết | Chưa xác định cùng snapshot | Chưa xác minh, không ghi 0 phút |
| Nhãn S2 nhưng số L02 còn 200 | Không nhận nhãn làm chuẩn | Có bất nhất về bằng chứng | Không đạt, điều tra đúng đường nạp/logic |

Công thức tuổi nguồn là `giờ quan sát − SOURCE_AS_OF` sau khi chuẩn hóa timezone. Nếu kết quả âm, không đổi thành 0 để vượt cổng; kiểm dữ liệu thời gian, đồng hồ hoặc quy ước mốc. Giờ chạy thành công và mốc nguồn đo hai điều khác nhau.

### 7.2. Không tự nhận tính nguyên tử giữa nhiều object

Giả sử fact đã ở S2 nhưng bảng thuộc tính cần dùng vẫn ở mốc khác. Hai câu đọc đều thành công chưa chứng minh một snapshot nghiệp vụ nhất quán. Hợp đồng phải chốt khả năng kết hợp các mốc nào được phép, thuộc tính nào được phép độc lập và bằng chứng nào cho thấy đó là lựa chọn có chủ đích.

Trong fixture, bảng tên là danh mục tĩnh của ca. Nếu dự án thật thay bằng dimension phụ thuộc thời gian, cần thêm key date/hiệu lực và bộ kiểm riêng. Không suy ra một nhãn batch giống nhau ở hai phía là giao dịch nguyên tử của Datasphere. Marker chỉ là một phần bằng chứng, cần đi cùng nội dung và cơ chế thực được xác nhận.

### 7.3. Bản chốt không phải bản cũ bị đổi tên

NOV_CLOSE/S1 đúng khi chính sách chốt cho phép S1, phạm vi U_AB được duyệt và số 1750 USD/400 EUR khớp. Nó không được quảng bá là số hiện hành lúc 09:30. Ngược lại, S2 có mới hơn cũng không tự thay thế một hồ sơ đã duyệt tại S1.

Nếu nghiệp vụ quyết định mở lại kỳ, cần một phiên bản chốt mới và liên kết tới hồ sơ trước, không ghi đè số cũ rồi giữ nguyên dấu phê duyệt. Cách lưu và khả năng kỹ thuật cụ thể phải theo thiết kế sản phẩm được cho phép; bài chỉ xác định điều kiện bằng chứng, không chạy một đường archive trên tenant.

Một bản chốt cần tối thiểu: ID sản phẩm và phiên bản; snapshot/mốc nguồn; hợp đồng logic; audience; schema; tập khóa hoặc bằng chứng toàn vẹn tương xứng; số kiểm soát tách currency; người chấp nhận; điều kiện thay thế; và giới hạn sử dụng. Tổng tiền khớp một lần không thay danh mục này.

## 8. Oracle tham chiếu chỉ xử lý dữ liệu tổng hợp

Chương trình JavaScript sau tự chứa toàn bộ fixture và một số phép kiểm. Nó **không mô phỏng engine quyền SAP**, không gọi API và không cấp quyền. Hàm `scope` chỉ tạo tập kỳ vọng độc lập cho bài học. Muốn ghi nhận runtime PASS phải đối chiếu kết quả thực của đúng đường được phép với tập kỳ vọng này.

Các số dùng đơn vị nguyên nhỏ của fixture nên nằm trong miền số nguyên an toàn của JavaScript. Với dữ liệu thật có scale hoặc giá trị lớn, phải chọn biểu diễn chính xác và hợp đồng làm tròn phù hợp; không chép cách tính Number này vào mọi sản phẩm tài chính.

```javascript
"use strict";
const raw = [
  ["L01","A100",2026,"011","0L","POSTED","D001","10","P1","USD",1000,600],
  ["L02","A100",2026,"011","0L","POSTED","D001","20","P2","USD",200,120],
  ["L03","A100",2026,"011","0L","POSTED","D002","10","P1","USD",-100,-60],
  ["L04","A100",2026,"011","0L","POSTED","D003","10","P3","USD",0,0],
  ["L05","A100",2026,"011","0L","POSTED","D004","10","P2","EUR",300,180],
  ["L06","A100",2026,"011","0L","POSTED","D005","10","P9","USD",50,30],
  ["L07","B200",2026,"011","0L","POSTED","D006","10","P1","USD",800,500],
  ["L08","B200",2026,"011","0L","POSTED","D007","10","P2","USD",-200,-120],
  ["L09","B200",2026,"011","0L","POSTED","D008","10","P3","EUR",100,60],
  ["L10","C300",2026,"011","0L","POSTED","D009","10","P1","USD",900,500],
  ["L11","A100",2026,"012","0L","POSTED","D010","10","P1","USD",400,240],
  ["L12","A100",2026,"011","0L","DRAFT","D011","10","P1","USD",500,300],
  ["L13","A100",2025,"011","0L","POSTED","D012","10","P1","USD",80,48],
  ["L14","A100",2026,"011","2L","POSTED","D013","10","P1","USD",70,42]
];
function row(a, snapshot) {
  const [id,company,year,period,ledger,state,doc,item,product,ccy,net,cost]=a;
  return {source:"SYN_ERP",client:"100",id,company,year,period,ledger,
          state,doc,item,product,ccy,net,cost,snapshot};
}
const S1 = raw.map(a=>row(a,"S1"));
const S2 = S1.map(r=>({...r,snapshot:"S2",
  ...(r.id==="L02" ? {net:250,cost:150} : {})}));
S2.push(row(["L15","A100",2026,"011","0L","POSTED","D014","10","P2","USD",150,90],"S2"));
S2.push(row(["L16","B200",2026,"011","0L","POSTED","D015","10","P3","EUR",-20,-12],"S2"));
const access = {U_A:["A100"],U_AB:["A100","B200"],U_NONE:[]};
function scope(rows, user) {
  if (!Object.hasOwn(access,user)) throw new Error("UNKNOWN_PERSONA");
  return rows.filter(r=>r.source==="SYN_ERP" && r.client==="100"
    && r.year===2026 && r.period==="011" && r.ledger==="0L"
    && r.state==="POSTED" && access[user].includes(r.company));
}
const docKey = r=>JSON.stringify([r.source,r.client,r.company,r.year,r.ledger,r.doc]);
const key = r=>JSON.stringify([r.source,r.client,r.company,r.year,r.ledger,r.doc,r.item]);
function unique(rows) {
  const m = new Map();
  for (const r of rows) {
    if ([r.source,r.client,r.company,r.year,r.ledger,r.doc,r.item].some(x=>x==null))
      throw new Error("NULL_KEY");
    const k=key(r);
    if (m.has(k)) throw new Error("DUPLICATE_KEY");
    m.set(k,r);
  }
  return m;
}
function controls(rows) {
  unique(rows);
  const groups={};
  for (const r of rows) {
    if (!Number.isSafeInteger(r.net) || !Number.isSafeInteger(r.cost))
      throw new Error("MISSING_OR_UNSAFE_AMOUNT");
    const g=groups[r.ccy]??={rows:0,docs:new Set(),net:0,cost:0,absNet:0};
    g.rows++; g.docs.add(docKey(r)); g.net+=r.net; g.cost+=r.cost;
    g.absNet+=Math.abs(r.net);
  }
  const result={rows:rows.length,docs:new Set(rows.map(docKey)).size,groups:{}};
  for (const [ccy,g] of Object.entries(groups)) {
    result.groups[ccy]={rows:g.rows,docs:g.docs.size,net:g.net,cost:g.cost,
      margin:g.net-g.cost,absNet:g.absNet};
  }
  return result;
}
function compare(expected, observed) {
  const e=unique(expected), o=unique(observed);
  const missing=[...e.keys()].filter(k=>!o.has(k));
  const extra=[...o.keys()].filter(k=>!e.has(k));
  const changed=[];
  for (const [k,a] of e) if (o.has(k)) {
    const b=o.get(k);
    if ([a.net,a.cost,b.net,b.cost].some(x=>!Number.isSafeInteger(x)))
      throw new Error("NON_COMPARABLE_AMOUNT");
    if (["period","state","product","ccy","net","cost","snapshot"].some(f=>a[f]!==b[f]))
      changed.push({id:a.id,netDelta:b.net-a.net,costDelta:b.cost-a.cost});
  }
  return {missing,extra,changed,ok:!missing.length&&!extra.length&&!changed.length};
}
function eq(actual,expected,label) {
  if (JSON.stringify(actual)!==JSON.stringify(expected))
    throw new Error(label+": "+JSON.stringify(actual));
}
function mustReject(fn, message) {
  let caught=false;
  try { fn(); } catch(e) { caught=e.message===message; }
  if (!caught) throw new Error("EXPECTED_"+message);
}
const a1=scope(S1,"U_A"), ab1=scope(S1,"U_AB"), a2=scope(S2,"U_A"), ab2=scope(S2,"U_AB");
eq(controls(a1),{rows:6,docs:5,groups:{
  USD:{rows:5,docs:4,net:1150,cost:690,margin:460,absNet:1350},
  EUR:{rows:1,docs:1,net:300,cost:180,margin:120,absNet:300}}},"A_S1");
eq(controls(ab1).groups.USD.net,1750,"AB_S1_USD");
eq(controls(ab1).groups.USD.cost,1070,"AB_S1_COST");
eq([controls(ab1).rows,controls(ab1).docs],[9,8],"AB_S1_COUNTS");
eq(controls(ab1).groups.EUR.net,400,"AB_S1_EUR");
eq([controls(a2).rows,controls(a2).docs],[7,6],"A_S2_COUNTS");
eq([controls(a2).groups.USD.net,controls(a2).groups.USD.cost],[1350,810],"A_S2_USD");
eq([controls(ab2).rows,controls(ab2).docs],[11,10],"AB_S2_COUNTS");
eq([controls(ab2).groups.USD.net,controls(ab2).groups.USD.cost],[1950,1190],"AB_S2_USD");
eq([controls(ab2).groups.EUR.net,controls(ab2).groups.EUR.cost],[380,228],"AB_S2_EUR");
eq(scope(S1,"U_NONE").length,0,"NO_ACCESS_EXPECTATION");
eq(compare(a1,a1).ok,true,"IDENTICAL");
const lostZero=a1.filter(r=>r.id!=="L04");
eq(controls(lostZero).groups.USD.net,1150,"LOST_ZERO_NET");
eq(compare(a1,lostZero).missing.length,1,"LOST_ZERO_KEY");
const compensated=a1.map(r=>({...r,net:r.net+(r.id==="L01"?-25:r.id==="L02"?25:0)}));
eq(controls(compensated).groups.USD.net,1150,"COMPENSATING_NET");
eq(compare(a1,compensated).changed.reduce((s,r)=>s+Math.abs(r.netDelta),0),50,"ABS_DELTA");
mustReject(()=>controls([...a1,{...a1.find(r=>r.id==="L04")}]),"DUPLICATE_KEY");
mustReject(()=>controls([...a1,...a2]),"DUPLICATE_KEY");
const nullMoney=a1.map(r=>({...r,net:r.id==="L02"?null:r.net}));
mustReject(()=>controls(nullMoney),"MISSING_OR_UNSAFE_AMOUNT");
mustReject(()=>scope(S1,"UNKNOWN"),"UNKNOWN_PERSONA");
const text=[{product:"P1",lang:"vi"},{product:"P1",lang:"en"},
  {product:"P2",lang:"vi"},{product:"P2",lang:"en"},
  {product:"P3",lang:"vi"},{product:"P3",lang:"en"}];
function leftEnrich(rows,lang) {
  return rows.flatMap(r=>{
    const hits=text.filter(t=>t.product===r.product && (lang===null||t.lang===lang));
    return hits.length ? hits.map(t=>({...r,labelLang:t.lang})) : [{...r,labelLang:null}];
  });
}
const badJoin=leftEnrich(a1,null), goodJoin=leftEnrich(a1,"vi");
eq(badJoin.length,11,"BAD_JOIN_ROWS");
eq(badJoin.filter(r=>r.ccy==="USD").reduce((s,r)=>s+r.net,0),2250,"BAD_JOIN_NET");
eq(goodJoin.length,6,"GOOD_JOIN_ROWS");
eq(compare(a1,goodJoin).ok,true,"GOOD_JOIN_VALUES");
eq(goodJoin.filter(r=>r.labelLang===null).map(r=>r.id),["L06"],"MISSING_TEXT");
const observedAt=Date.parse("2026-12-17T09:30:00+07:00");
const age=t=>(observedAt-Date.parse(t))/60000;
eq(age("2026-12-17T09:00:00+07:00"),30,"S1_AGE");
eq(age("2026-12-17T09:20:00+07:00"),10,"S2_AGE");
eq(age("2026-12-17T09:20:00+07:00")<=15,true,"CURRENT_FRESHNESS");
console.log("SYNTHETIC_ORACLE_PASS: contract, scope, snapshots, keys, money, joins and age");
```

Oracle cố ý từ chối khóa trùng trước khi so tiền. Khi khóa hai phía đều duy nhất, `compare` kiểm sự hiện diện hai chiều và các thuộc tính nghiệp vụ đã chọn. Trong dự án thật phải xác định danh sách thuộc tính đầy đủ theo hợp đồng; không mặc định các cột không nằm trong hàm là đã được kiểm.

`controls([])` trả số dòng/chứng từ 0 và không có nhóm tiền. Đó là trạng thái “không có dòng trong tập kỳ vọng”, không phải một giao dịch có NET=0. Bài không dùng kết quả này để kết luận hệ thống đã từ chối quyền đúng; lỗi truy cập, không có dòng và truy vấn chưa chạy cần trạng thái quan sát riêng.

## 9. Quy trình nghiệm thu trước khi dùng lại trong sản phẩm

### 9.1. Năm cổng theo thứ tự

**Cổng 1, mục đích và đường kỹ thuật:** xác nhận nguồn, space nhận, loại object và chế độ dùng lại phù hợp; phần chưa có tài liệu hoặc chưa biết capability giữ trạng thái chưa xác minh. Không đổi sang internal artifact hoặc raw table chỉ vì ứng viên hiện tại không đáp ứng.

**Cổng 2, hợp đồng và audience:** chốt V1, nguồn dữ liệu, các persona, quyền lưu nếu có và dependencies. Người nhận không tự phê duyệt việc lưu một bản rộng hơn quyền tiêu thụ mà họ cần.

**Cổng 3, số liệu:** kiểm schema, khóa NULL/trùng, tập khóa hai chiều, số đo từng dòng và tổng riêng currency. Nếu lỗi ngay tại khóa, không dùng một join nhiều-nhiều để chứng minh delta bằng 0.

**Cổng 4, thời gian và nhất quán:** kiểm mốc nguồn, các đối tượng liên quan, độ mới hoặc phiên bản chốt theo đúng hợp đồng. Không dán S2 lên bản S1 để vượt ngưỡng.

**Cổng 5, thay đổi và vận hành:** ghi owner, dependencies xuống sản phẩm tiêu thụ, sự kiện cần kiểm lại và điều kiện ngừng. Chỉ phần có bằng chứng thực chạy được mới có kết luận runtime; phần tính toán fixture không được đổi thành log của SAP.

### 9.2. Ma trận ca kiểm tra độc lập

| ID | Đầu vào/biến thể riêng | Phép kiểm | Kỳ vọng và quyết định |
|---|---|---|---|
| SH-01 | U_A/S1, V1 gốc | Khóa và tiền | 6 dòng/5 chứng từ; 1150 USD và 300 EUR; đúng nội dung S1 |
| SH-02 | U_AB/S1, cùng V1 | Khóa và phạm vi | 9 dòng/8 chứng từ; thêm đúng L07–L09; không có C300 |
| SH-03 | U_NONE | Ma trận ca không cho phép | Không có dữ liệu sản phẩm; runtime chưa chạy không ghi PASS |
| SH-04 | U_A/S2, quan sát 09:30 | Nội dung và tuổi nguồn | 7 dòng/6 chứng từ; 1350 USD/300 EUR, tuổi 10 phút |
| SH-05 | U_A/S1 nhưng gọi là hiện hành | Độ mới | Tuổi 30 phút; từ chối hợp đồng hiện hành dù số S1 đúng |
| SH-06 | NOV_CLOSE/S1 được duyệt | Hợp đồng chốt | Giữ đúng S1; không tự chuyển sang S2 |
| SH-07 | Mất L04 | Khóa, số dòng, chứng từ | Không đạt dù USD vẫn 1150 |
| SH-08 | L01 −25, L02 +25 | Delta theo khóa | Hai dòng sai, abs delta 50 USD; không đạt |
| SH-09 | Lặp L04 | Tần suất khóa | Phát hiện duplicate trước khi so tiền |
| SH-10 | Nối A100/S1 và S2 | Khóa/snapshot | 13 dòng/7 khóa; không phải tập hiện hành hợp lệ |
| SH-11 | Join tên thiếu LANG | Số lần khớp và tiền | 11 dòng; 2250 USD/600 EUR; không đạt |
| SH-12 | Left join tên vi đúng | Khóa và ngoại lệ | 6 dòng, tiền gốc; P9 giữ thiếu tên |
| SH-13 | Inner join tên vi | Độ phủ | Mất L06; 5 dòng/4 chứng từ; USD=1100; không đạt |
| SH-14 | L02 có NET=NULL | Tính đủ số tiền | Giữ ngoại lệ; không đổi NULL thành 0 hoặc công bố tổng đầy đủ |
| SH-15 | Đổi định nghĩa NET nhưng giữ schema | Kiểm ngữ nghĩa | Không chấp nhận bằng schema; cần hợp đồng/fixture phiên bản mới |
| SH-16 | Unshare khi còn đối tượng nhận phụ thuộc | Phân tích ảnh hưởng | Chưa lập lịch ngừng trước khi xác định và xử lý dependency |

Mỗi ca SH-07 đến SH-15 bắt đầu lại từ fixture hoặc điều kiện riêng được nêu, không cộng các lỗi lại rồi so với một bộ số. SH-16 là ca kiểm thiết kế/quy trình, không phải hành động Unshare được chạy trong bài.

### 9.3. Hồ sơ kết luận đã điền cho thiết kế mẫu

| Mục | Nội dung của hồ sơ |
|---|---|
| Quyết định hiện hành | Đưa phương án A vào PoC có kiểm soát cho SP_SALES; chưa tuyên bố tenant đã đạt |
| Đường cần kiểm | SP_CORE/V_DOC_V1 → SP_SALES/view nhận → người đọc U_A |
| Kỳ vọng tại 09:30 | S2, 7 dòng/6 chứng từ; 1350/810/540 USD và 300/180/120 EUR |
| Điều kiện thời gian | SOURCE_AS_OF=09:20+07, tuổi 10 phút; ngưỡng bài 15 phút |
| Ngoại lệ master data | L06/P9 chưa có text vi; giữ fact và cờ chất lượng, không gọi master đầy đủ |
| Hồ sơ chốt | NOV_CLOSE/S1 là sản phẩm khác; cần đường giữ S1 và quyền lưu riêng được duyệt |
| Bằng chứng hiện có | Fixture, phép tính và oracle tổng hợp; nguồn tài liệu sản phẩm |
| Bằng chứng chưa có | Runtime Share/DAC/identity, consistency thực, khả năng và hiệu năng đường lưu |
| Điều kiện dừng | Sai phạm vi, khóa trùng/thiếu, amount chưa đủ, khác mốc không được phép hoặc thiếu căn cứ danh tính |
| Chủ xử lý | Chủ nguồn cho logic và mốc; chủ nhận cho biến đổi và báo cáo; đầu mối quyền cho scope; vận hành cho lịch/trạng thái |

Tách “quyết định chọn hướng” và “nghiệm thu đã chạy” giúp người đọc không hiểu nhầm. Một đề xuất khả thi dựa tài liệu và fixture vẫn còn cần điều kiện thử nghiệm thực trong môi trường được phép.

## 10. Thay đổi, ngừng chia sẻ và trách nhiệm liên space

### 10.1. Có dependency trực tiếp và sản phẩm phía sau

Một view nhận có thể được một analytic model hoặc báo cáo dùng tiếp. Khi nguồn thay cột, kỳ hoặc thời gian nạp, ảnh hưởng không dừng ở đối tượng đang có biểu tượng share. [SAP Outlining Objects](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74) phân biệt lineage và impact; dùng công cụ phù hợp cùng danh mục sản phẩm để xác định phạm vi kiểm lại.

Trong case, thay đổi tên PRODUCT_TEXT chỉ cần kiểm subset phù hợp nếu hợp đồng và nghĩa không đổi; thay đổi khóa hoặc chuyển NET sang loại tiền khác cần đánh giá rộng hơn. Đừng chọn bộ ca nhỏ chỉ vì truy vấn vẫn chạy. Chủ nhận chịu trách nhiệm liệt kê phép tính và hiện vật đã thêm phía mình.

### 10.2. Unshare không phải nút thu hồi an toàn cho mọi hiện vật

SAP Learning mô tả việc unshare có thể bị chặn khi còn đối tượng dùng trực tiếp ở space nhận. Thiết kế ngừng phải xem dependencies và phối hợp điều chỉnh sản phẩm trước, không mặc định một lịch “tắt lúc 17:00” sẽ thành công. Không xóa hoặc phá đối tượng để ép thu hồi.

Kế hoạch ngừng trong bài chỉ là checklist trách nhiệm:

1. Chủ nguồn xác định lý do, đối tượng, hợp đồng và space bị ảnh hưởng.
2. Chủ nhận xác nhận sản phẩm dùng trực tiếp lẫn sản phẩm phía sau và các bản lưu được quản lý.
3. Cả hai chốt phương án thay thế/không thay thế, kiểm số và quyền của phương án đó.
4. Người có thẩm quyền thực hiện thay đổi trong quy trình riêng được duyệt.
5. Kiểm lại đường cũ, đường mới và bản lưu thuộc phạm vi quản lý; ghi phần chưa xác minh.

Không coi việc nguồn ngừng đọc được là bằng chứng một tệp đã xuất trước đó không còn tồn tại. Cũng không sao chép rộng dữ liệu ra ngoài để “dự phòng” một lần ngừng mà chưa được duyệt.

### 10.3. Ai nhận ngoại lệ nào?

| Phát hiện | Đầu mối chính trong case | Bằng chứng tối thiểu cần bàn giao |
|---|---|---|
| U_A thấy L07/B200 | Chủ dữ liệu và đầu mối bảo mật | Ca, đường đọc, persona, mốc, khóa ngoại lệ tối thiểu; dừng phân phối |
| Nguồn đúng nhưng join nhận nhân dòng | Chủ kỹ thuật SP_SALES | Khóa, số lần khớp, điều kiện join, số trước/sau |
| S1 bị gắn nhãn S2 | Chủ vận hành và chủ dữ liệu | Marker, giá trị L02, tập khóa và lịch sử lượt nạp liên quan |
| Cần giữ S1 nhưng chỉ có view hiện hành | Chủ sản phẩm SP_FIN | Yêu cầu tái lập và điểm thiếu của thiết kế, không tự tạo bản sao |
| Thay cột ảnh hưởng báo cáo nhận | Chủ nguồn cùng chủ nhận | Manifest, impact, hợp đồng cũ/mới và test bị ảnh hưởng |
| Không rõ identity của tác vụ | Đầu mối quản trị danh tính | ID lượt/đường đọc và cấu hình tham chiếu không chứa secret |

## Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| Share raw table rồi yêu cầu lọc A100 ở báo cáo | Filter không phải kiểm soát quyền; dữ liệu B200/C300 có thể đã đi vào đường nhận | Chốt đối tượng bảo vệ phù hợp và kiểm persona trên đúng đường, không mở rộng raw scope |
| Gọi shared view là bản chốt | Tham chiếu không tự giữ S1; sửa nguồn sang S2 có thể làm mất khả năng tái lập | Tách sản phẩm hiện hành/chốt, xác nhận đường giữ dữ liệu và quyền lưu được duyệt |
| Tưởng tên V1 khóa cả dữ liệu và logic mãi mãi | Quy ước tên không là bằng chứng phiên bản; hai kết quả cùng tên vẫn có thể khác mốc/định nghĩa | Ghi contract version, source version và marker dữ liệu riêng, chạy ca hồi quy tương ứng |
| Đếm DISTINCT khóa mà không đếm tần suất | Join lỗi vẫn có 6 khóa nhưng 11 dòng, làm tiền bị cộng lặp | Kiểm khóa duy nhất, số dòng và số lần khớp trước tổng hợp |
| Bỏ P9 vì không có tên | Inner join xóa L06/50 USD và một chứng từ, dù fact nguồn còn nguyên | Giữ fact, NULL text và cờ ngoại lệ theo hợp đồng; xử lý text ở đúng owner |
| Chỉ so net | Mất L04 hoặc hai delta bù nhau không đổi net, nên bỏ sót lỗi chi tiết | So khóa hai chiều, số dòng, giá trị từng khóa và abs delta; ca bù trừ phải báo 50 USD |
| Nối hai snapshot để không bỏ dữ liệu | Hai trạng thái của cùng khóa bị cộng lặp; U_A thành 13 dòng và USD 2500 | Theo hợp đồng ảnh chụp thay thế, chọn đúng snapshot và kiểm tần suất khóa |
| Gắn giờ chạy thành công thành SOURCE_AS_OF | Thời gian thao tác không phải mốc dữ liệu; S1 có thể bị trình bày như bản mới | Tính tuổi từ mốc nguồn của bản thực đọc; 09:30 so S1 phải là 30 phút |
| Persist phía trên nguồn có DAC mà không kiểm hạn chế | Capability theo vị trí DAC có thể không đáp ứng; số đúng chưa cho phép lưu | Giữ chưa đạt, chuyển thiết kế cho đầu mối có thẩm quyền; không gỡ bảo vệ để đạt tính năng |
| Chuyển CSN rồi coi đã chuyển số liệu chốt | Định nghĩa và dữ liệu có vòng đời khác nhau; có object chưa chứng minh có dữ liệu S1 | Xác định transport riêng, điều kiện deploy/nạp và đối chiếu dữ liệu riêng |
| Unshare rồi tuyên bố mọi bản sao đã thu hồi | Dependency có thể chặn ngừng tham chiếu, còn bản lưu/xuất có vòng đời riêng | Rà impact, xử lý dependencies theo phê duyệt và theo dõi từng hiện vật; ghi giới hạn kết luận |
| So hai persona rồi ép hai tổng bằng nhau | U_AB có thêm B200 đúng chính sách; ép tổng khớp làm sai phạm vi hoặc mất giao dịch | Giải thích phần giao và phần chênh bằng đúng L07–L09, tách USD/EUR, không đổi quyền |

## Bài thực hành

Mỗi bài độc lập, dùng dữ kiện đã công bố. Không thực hiện thao tác trên SAP hoặc cần tài khoản thật.

### Bài 1. Chọn đường cho hai mục đích

SP_SALES muốn số hiện hành lúc 09:30; SP_FIN muốn tái lập hồ sơ NOV_CLOSE/S1 sau một tháng. Viết quyết định ngắn cho từng bên, nêu điều gì shared view đáp ứng về hướng thiết kế và điều gì chưa chứng minh. Không đưa ra một đường copy protected view khi chưa xác minh hỗ trợ/quyền.

<details>
<summary>Tự đối chiếu Bài 1</summary>

SP_SALES ưu tiên kiểm phương án shared view V1 theo U_A, nhưng phải có bằng chứng S2, 7 khóa/6 chứng từ và 1350 USD/300 EUR; Share không tự chứng minh độ mới. SP_FIN cần sản phẩm chốt được quản trị giữ S1, logic V1 và audience U_AB; shared view hiện hành không tự tái lập S1. Đường lưu, quyền lưu và runtime của bản chốt còn chưa xác minh, nên quyết định chỉ là chọn thiết kế để kiểm tiếp. Không gỡ DAC hay lưu dữ liệu rộng hơn để đạt yêu cầu.

</details>

### Bài 2. Giải thích chênh giữa hai người dùng

Dùng S1, xác định tập khóa chỉ U_AB có, tính phần thêm theo từng currency và số chứng từ thêm. Có thể kết luận lỗi quyền nếu U_A và U_AB có hai tổng khác nhau không?

<details>
<summary>Tự đối chiếu Bài 2</summary>

Chỉ U_AB có L07/L08/L09 thuộc B200, ba dòng và ba chứng từ. USD thêm 800−200=600; COST thêm 500−120=380; MARGIN thêm 220. EUR thêm 100/60/40. Hai tổng khác nhau là kết quả kỳ vọng nếu phần giao A100 giống nhau và phần thêm đúng ba khóa này. Chỉ phép trừ hai tổng chưa chứng minh nguyên nhân quyền, cần danh tính và cấu hình phạm vi được xác nhận trên đường thật.

</details>

### Bài 3. Tổng đúng nhưng thiếu dòng

Một đầu ra U_A/S1 có NET USD=1150 và EUR=300, nhưng không có L04. Hãy tính số dòng/chứng từ còn lại và nêu kết luận. Nếu chỉ so phần trăm margin thì có thể bỏ qua lỗi không?

<details>
<summary>Tự đối chiếu Bài 3</summary>

Còn 5 dòng/4 chứng từ; D003 bị mất. L04 có NET=COST=0 nên net, cost và tỷ lệ tính từ tổng của các currency không đổi. Vẫn không đạt hợp đồng chi tiết vì thiếu khóa hợp lệ. Tỷ lệ khớp không thay phép kiểm sự hiện diện. Không tự bỏ điều kiện kiểm dòng 0 hoặc đổi grain để hợp thức hóa đầu ra.

</details>

### Bài 4. Chẩn đoán join tại space nhận

U_A/S1 sau làm giàu có 11 dòng, 6 LINE_ID phân biệt, USD=2250 và EUR=600. Hãy nêu nguyên nhân phù hợp với fixture, một phép kiểm để phân biệt và đầu ra sau sửa đúng. Nếu dùng inner join để bỏ NULL thì ảnh hưởng gì?

<details>
<summary>Tự đối chiếu Bài 4</summary>

Năm dòng L01–L05 khớp cả vi và en, L06 không khớp được giữ bởi left join. Kiểm số lần khớp theo PRODUCT/LANG và từng khóa fact; không chỉ COUNT DISTINCT. Với đúng một text vi cho mỗi P1/P2/P3, còn 6 dòng, USD=1150/EUR=300, L06 còn cờ thiếu text. Inner join vi sẽ mất L06: 5 dòng/4 chứng từ, USD=1100/EUR=300. Không coi thiếu mô tả là lý do xóa fact.

</details>

### Bài 5. Mốc mới và ảnh chụp thay thế

Lúc 09:30, một báo cáo đọc đúng S1; báo cáo khác đọc S2. Tính tuổi nguồn, xác định kết quả USD của U_A và giải thích vì sao append hai snapshot là sai. Nếu hồ sơ có nhãn NOV_CLOSE/S1, quyết định có đổi không?

<details>
<summary>Tự đối chiếu Bài 5</summary>

S1 tuổi 30 phút, S2 tuổi 10 phút. Theo hợp đồng hiện hành không quá 15 phút, S1 không đạt; S2 qua phần tính tuổi nếu nội dung/identity đúng. U_A/USD S1=1150, S2=1350. Append tạo 13 dòng/7 khóa, USD=2500, không phải 1350; mỗi snapshot là trạng thái thay thế. NOV_CLOSE/S1 là mục đích chốt riêng, nên S1 có thể đúng cho hồ sơ ấy nhưng phải giữ đúng phê duyệt/label và không quảng bá là số hiện hành.

</details>

### Bài 6. Tổng bù trừ và phạm vi kết luận

Trong một ca độc lập của U_A/S1, L01 NET giảm 25 và L02 NET tăng 25. Một người đề nghị chỉ chấp nhận grand total rồi ngừng share V1 ngay để chuyển V2. Hãy chỉ ra hai vấn đề khác nhau và lập bằng chứng tối thiểu cần có trước bước chuyển.

<details>
<summary>Tự đối chiếu Bài 6</summary>

Vấn đề số liệu: USD vẫn 1150 nhưng hai dòng sai, signed delta=0 và abs delta=50. Phải ghi hai khóa/giá trị hai phía, scope, snapshot và logic đang dùng; không nghiệm thu chỉ từ tổng. Vấn đề vòng đời: ngừng V1 cần xác định các đối tượng dùng trực tiếp, sản phẩm phía sau và phương án thay thế đã kiểm. Cần hợp đồng V2, so số/quyền/thời gian, impact và xác nhận chủ nhận; không union V1/V2 hoặc phá dependencies để ép unshare. Hai vấn đề không được gộp thành một thao tác đổi tên.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao một view đang chia sẻ có thể đọc dữ liệu đã cũ dù truy vấn vừa chạy thành công?
2. Tên object V1, phiên bản định nghĩa và snapshot S1 khác nhau thế nào?
3. Tại sao preview trong space nguồn không thay kết quả persona ở space nhận?
4. Cần kiểm gì trước khi kết luận một text hoặc hierarchy “đã được giữ ngữ nghĩa”?
5. Nếu downstream view không persist được do nguồn có DAC, có được bỏ DAC để đáp ứng hiệu năng không?
6. Bộ số theo currency khớp có đủ chứng minh không có mất/nhân dòng hoặc thay thuộc tính không?
7. Khi ngừng chia sẻ, vì sao phải quản lý bản lưu và sản phẩm phía sau riêng?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Truy vấn mới không làm dữ liệu nguồn mới lên. Cần SOURCE_AS_OF của đúng bản thực đọc và hợp đồng độ mới; bản nguồn đã nạp hoặc lưu có thể vẫn S1.
2. Tên là định danh/quy ước; phiên bản định nghĩa mô tả logic/cấu trúc; snapshot mô tả trạng thái dữ liệu theo mốc. Không suy một yếu tố từ yếu tố khác.
3. Vai trò và ranh giới thực thi khác nhau. Phải kiểm đúng object, identity, scope và đường tiêu thụ, không dùng quyền kỹ thuật để đại diện người xem.
4. Đúng object liên quan, khóa, ngôn ngữ/hiệu lực/key date và số lần khớp; giữ grain và số đo, phân loại orphan/thiếu mô tả. Chỉ thấy nhãn không đủ.
5. Không. Giữ chưa đạt và chuyển thiết kế cho chủ có thẩm quyền; xác minh đường kỹ thuật được hỗ trợ mà vẫn bảo vệ dữ liệu. Bài không cho phép gỡ hoặc vượt kiểm soát.
6. Không. Mất L04, lặp L04 và hai delta bù nhau đều có thể giữ tổng; cần tập khóa hai chiều, tần suất, thuộc tính và số tiền theo khóa.
7. Tham chiếu có dependencies, còn dữ liệu đã lưu/xuất có vòng đời riêng. Dừng đọc nguồn không tự chứng minh mọi sản phẩm và bản sao đã thay hoặc thu hồi.

</details>

## Checklist nghiệm thu trước bàn giao

- [ ] Nguồn, space nhận, object và loại đường dùng lại được ghi đúng; không nhầm Share với transport hoặc snapshot.
- [ ] Chủ dữ liệu, chủ kỹ thuật nguồn, chủ sản phẩm nhận và đầu mối quyền/vận hành có trách nhiệm rõ.
- [ ] Contract version, grain, khóa đầy đủ và semantics của NET/COST/currency được chốt.
- [ ] Persona và danh tính hiệu lực của đúng đường được xác nhận; không lấy filter thay quyền.
- [ ] Mỗi snapshot qua kiểm NULL/trùng khóa, tập khóa hai chiều và giá trị từng khóa.
- [ ] U_A/S1 giữ 6 dòng/5 chứng từ, 1150 USD/300 EUR; U_AB/S1 giữ 9/8 và 1750 USD/400 EUR.
- [ ] S2 của U_A giữ 7/6 và 1350 USD/300 EUR; không cộng S1 với S2.
- [ ] Text vi không làm nhân dòng; L06/P9 còn nguyên với ngoại lệ thiếu tên.
- [ ] SOURCE_AS_OF, giờ quan sát và chính sách hiện hành/chốt tách biệt, có timezone.
- [ ] Bản lưu nếu cần có quyền lưu, đường hỗ trợ, bảo vệ, lịch, retention và số kiểm soát riêng.
- [ ] Constraints của DAC/persistence được đánh giá, không gỡ bảo vệ để đạt tính năng.
- [ ] Thay đổi/ngừng có dependency, impact, phương án thay và kiểm lại sản phẩm phía sau.
- [ ] Tài liệu, kết quả fixture và runtime được phân biệt; chưa chạy không được ghi SAP PASS.

## Tài liệu tham khảo

Các nguồn SAP dưới đây dùng để kiểm tra đặc tính sản phẩm. Mã space, hợp đồng V1, fixture, ngưỡng 15 phút, sơ đồ trách nhiệm và các tiêu chí của bài là thiết kế học tập tự xây dựng. Một số trang SAP Help tương tác không trả văn bản trực tiếp; phần tương ứng được kiểm qua chỉ mục SAP chính thức, còn các trang SAP Learning và tài liệu SAP-docs được đọc trực tiếp. Khi áp dụng phải chọn đúng loại space, sản phẩm và phiên bản của tenant.

1. [SAP Help — Sharing Entities and Task Chains to Other Spaces](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/64b318f8afd74bb78467cf56eb44294f.html?locale=en-US): chia sẻ entity và các dependency liên quan; bài không suy từ đó rằng mọi loại object có cùng cơ chế share.
2. [SAP Learning — Outlining Objects in SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-objects-in-sap-datasphere_e433cdfd-d2c9-4b74-86ce-526090925d74): tham chiếu một chiều, sử dụng nguồn tại space nhận, impact/lineage và vòng đời object.
3. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3): kiểm soát dòng và đường thực thi khi share/consume; không thay thế xác nhận quyền thực.
4. [SAP-docs — Securing Data with Data Access Controls](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Access-Control/securing-data-with-data-access-controls-a032e51.md): giới hạn bảo vệ tại space nguồn và các cân nhắc thiết kế bảo mật.
5. [SAP-docs — Persisted Views and Data Access Control](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-data-access-control-7a4a983.md): phân biệt DAC gắn trực tiếp với DAC ở nguồn khi đánh giá persistence.
6. [SAP-docs — Persisted Views and Memory Consumption](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Data-Integration-Monitor/persisted-views-and-memory-consumption-e3d0495.md): lưu kết quả và nhu cầu tài nguyên, không phải SLA của chia sẻ.
7. [SAP-docs — Importing Objects from a CSN/JSON File](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Acquiring-Preparing-Modeling-Data/Creating-Finding-Sharing-Objects/importing-objects-from-a-csn-json-file-23599e6.md): nhập định nghĩa/dependencies và bước deploy riêng; không nhầm với lưu số liệu chốt.
8. [SAP Help — Privileges and Permissions](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/d7350c6823a14733a7a5727bad8371aa.html): tra quyền phù hợp cho vai trò và hoạt động; bài không thực hiện cấp hoặc thay quyền.
