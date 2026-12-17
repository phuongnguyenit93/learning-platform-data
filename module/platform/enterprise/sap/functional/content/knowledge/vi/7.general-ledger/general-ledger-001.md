# Cấu hình chart of accounts và assignment cho company code

Chart of accounts, viết tắt CoA, là khung tổ chức các tài khoản sổ cái mà một hoặc nhiều company code sử dụng. Trong SAP Functional, cấu hình CoA và gán cho company code đặt nền cho việc tạo tài khoản, ghi nhận chứng từ FI, tích hợp với MM/SD/PP và theo dõi chi phí CO.

Ba công việc cần tách rõ là **định nghĩa CoA**, **gán operating CoA cho company code** và **chuẩn bị từng G/L account để sử dụng tại company code**. Hoàn tất hai việc đầu không tự tạo toàn bộ tài khoản, không mở rộng chúng tới mọi company code và không bảo đảm các bút toán tích hợp đã xác định đúng tài khoản.

Bài học trình bày cách thiết kế, thực hiện và kiểm chứng các công việc này. Quy trình tạo CoA mới bằng IMG được đặt trong phạm vi ECC hoặc S/4HANA on-premise/Private Edition có hỗ trợ và được giao quyền. Public Edition có nội dung cùng giới hạn khác, được phân biệt riêng để tránh áp dụng một thủ tục cho mọi hệ SAP.

## 1. Hiểu đúng quan hệ CoA – company code – G/L account

Company code là đơn vị tổ chức của Financial Accounting dùng để lập bộ sổ và báo cáo tài chính tương ứng. Operating chart of accounts là hệ thống tài khoản dùng cho các bút toán vận hành của company code đó.

Mỗi company code có một operating CoA. Một operating CoA có thể được nhiều company code dùng chung. Đây là quan hệ nhiều company code cùng tham chiếu một khung tài khoản, không phải việc các company code dùng chung mọi số dư. SAP mô tả các vai trò CoA tại [SAP Help: Chart of Accounts](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/a8aaa72cb39a48528b39b61623c15baa/9f53c2531bb9b44ce10000000a174cb4.html).

Có thể hình dung:

    Operating CoA ZOP1
        ├─ G/L 642100: thông tin chung cấp CoA
        │     ├─ Dữ liệu sử dụng tại company code V100
        │     └─ Dữ liệu sử dụng tại company code V200
        └─ G/L 338800: thông tin chung cấp CoA
              ├─ Dữ liệu sử dụng tại company code V100
              └─ Có thể chưa được mở rộng tại V200

Tên mã trong sơ đồ chỉ là ví dụ học tập. Nó thể hiện rằng V100 và V200 có thể dùng cùng ZOP1 nhưng một tài khoản vẫn chưa dùng được ở V200 nếu thiếu dữ liệu cần thiết cấp company code.

Các khái niệm dễ nhầm cần được phân biệt:

| Khái niệm | Vai trò | Không thay thế cho |
|---|---|---|
| CoA ID | Định danh khung tài khoản | Số G/L account |
| G/L account | Đối tượng nhận bút toán với thuộc tính kiểm soát | Company code hoặc ledger |
| Account group | Nhóm kiểm soát cách tạo G/L, dải số và trường dữ liệu | Operating CoA assignment |
| Ledger | Cấu trúc ghi nhận/phục vụ góc nhìn kế toán theo thiết kế | CoA hoặc FSV |
| Financial Statement Version, FSV | Cấu trúc trình bày, phân loại tài khoản cho báo cáo | CoA hoặc dữ liệu tài khoản |
| Company code assignment | Chọn operating CoA của company code | Mở rộng mọi G/L account tự động |

Gán cùng chart cho hai company code không hợp nhất pháp nhân, không gộp ledger và không xóa ranh giới số dư theo company code. Cũng không có nghĩa mọi thông số như account currency, tax category hoặc field status của G/L phải giống nhau tại hai đơn vị.

## 2. Phân biệt operating, group và country chart of accounts

### 2.1. Operating CoA là khung cho hạch toán thường xuyên

Operating CoA chứa các tài khoản dùng cho giao dịch hằng ngày. FI sử dụng khung này; việc kết nối với CO cần bảo đảm thiết kế tương thích.

Ví dụ, V100 và V200 cùng sử dụng ZOP1 để cùng hiểu 642100 là một tài khoản chi phí theo danh mục đã thống nhất. Từng company code vẫn có dữ liệu sử dụng và phát sinh riêng.

### 2.2. Group CoA phục vụ ánh xạ ở góc nhìn tập đoàn

Group CoA là một khung bổ sung dùng cho mục đích báo cáo tập đoàn theo thiết kế. Trong mô hình cấu hình cổ điển, nó được liên kết với operating CoA, còn G/L account vận hành có group account number tương ứng.

Ví dụ, các operating account chi tiết ở hai operating CoA khác nhau có thể được ánh xạ sang nhóm tài khoản báo cáo chung. Chỉ gán Group CoA ở định nghĩa chart chưa tạo đủ mapping từng tài khoản và chưa hoàn thành một giải pháp hợp nhất.

Không đồng nhất group chart trong G/L với toàn bộ cấu hình SAP Group Reporting hoặc FS item/consolidation chart của sản phẩm hợp nhất. Nếu dự án dùng giải pháp consolidation, cần thiết kế mapping và quy trình riêng của giải pháp đó.

### 2.3. Country CoA là góc nhìn tài khoản bổ sung theo địa phương

Country-specific hoặc alternative chart cho phép đáp ứng nhu cầu trình bày theo hệ thống số tài khoản địa phương trong phạm vi sản phẩm hỗ trợ. Nó được gán theo company code, và alternative account number ở dữ liệu G/L liên kết tài khoản vận hành với tài khoản tương ứng.

SAP mô tả vai trò group/country chart và việc ánh xạ tài khoản tại [Identifying the Chart of Accounts Types](https://learning.sap.com/courses/defining-general-ledger-master-records/identifying-the-chart-of-accounts-types).

| Nội dung | Operating CoA | Group CoA | Country/alternative CoA |
|---|---|---|---|
| Mục đích chính | Hạch toán vận hành | Góc nhìn tài khoản cho báo cáo tập đoàn | Góc nhìn tài khoản địa phương |
| Quan hệ cấu hình chính | Gán cho company code | Liên kết với operating chart theo mô hình hỗ trợ | Gán cho company code |
| Mapping tài khoản | Tài khoản sử dụng trong giao dịch | Group account number ở tài khoản vận hành | Alternative account number ở cấp phù hợp |
| Có bắt buộc cho mọi thiết kế không? | Có operating chart cho company code | Không mặc định bắt buộc | Không mặc định bắt buộc |
| Có tự tạo báo cáo hoàn chỉnh không? | Không | Không | Không |

Đừng tạo country CoA chỉ vì doanh nghiệp hoạt động ở nhiều quốc gia nếu nhu cầu có thể được giải quyết đúng bằng khung vận hành và reporting đã thiết kế. Ngược lại, không kết luận dùng chung CoA là đủ đáp ứng mọi yêu cầu báo cáo địa phương.

CoA không tự chứng nhận việc tuân thủ một chế độ kế toán. Nhóm triển khai phải xác nhận nội dung tài khoản, mapping và cấu trúc báo cáo theo yêu cầu được doanh nghiệp chấp nhận; các mã trong bài không đại diện một danh mục pháp định.

## 3. Quyết định thiết kế trước khi cấu hình

Trước khi tạo chart mới hoặc sử dụng chart có sẵn, cần một bảng thiết kế có thể kiểm tra. Không chọn mã cùng độ dài tài khoản chỉ để giống một bài demo.

| Quyết định | Câu hỏi phải trả lời | Tác động |
|---|---|---|
| Dùng chart có sẵn hay chart mới | Nội dung hiện có có đáp ứng scope và kiến trúc không? | Khối lượng tài khoản, mapping và tích hợp |
| Phạm vi company code | Đơn vị nào dùng chung operating chart? | Quản trị dữ liệu chung và CO |
| Quy ước số tài khoản | Độ dài, các khoảng số, quy tắc dành chỗ | Khả năng mở rộng và ánh xạ |
| Maintenance language | Ngôn ngữ duy trì gốc của tên tài khoản | Duy trì và dịch mô tả |
| Group/country chart | Có nhu cầu cụ thể và mapping được duyệt không? | Dữ liệu bổ sung và reporting |
| Loại tài khoản | Balance sheet, P&L, primary/secondary costs theo hệ | Hành vi FI/CO và khóa sổ |
| Account group | Nhóm nào kiểm soát trường và dải số? | Chất lượng master data |
| Retained earnings | Quy tắc cho P&L account type nào? | Carryforward và đóng năm |
| Vòng đời | Nguồn cấu hình, đích test, dữ liệu và transport nào? | Tính nhất quán giữa môi trường |

Nếu company code đã vận hành, đổi operating CoA không phải một bài chỉnh assignment đơn giản. Phải đánh giá dữ liệu chủ, chứng từ, số dư, tài khoản tự động, giao dịch mở, CO, báo cáo và phương án chuyển đổi được hỗ trợ. Không sửa field assignment hoặc dữ liệu bảng để “đổi hệ thống tài khoản” sau khi đã có phát sinh.

Trong phạm vi bài thực hành chính, các company code mới chưa có giao dịch; CoA được thiết kế trước khi mở rộng tài khoản và chạy test. Đây là điều kiện quan trọng để không biến một bài cấu hình nền thành hướng dẫn chuyển đổi dữ liệu đang vận hành.

## 4. Cấu hình định nghĩa CoA trên môi trường dùng IMG

### 4.1. Điểm truy cập và các trường cốt lõi

Ở ECC hoặc S/4HANA on-premise/Private Edition có hỗ trợ, tìm IMG activity **Edit Chart of Accounts List**. OB13 là transaction thường dùng cho hoạt động này; đường dẫn hiển thị có thể khác theo release, vì vậy xác nhận bằng tên activity và trợ giúp hệ thống.

Các thuộc tính cốt lõi gồm mã chart, mô tả, maintenance language, độ dài số tài khoản, group chart nếu sử dụng và trạng thái block. SAP giới thiệu các thuộc tính này tại [Managing the Basic Settings of a Chart of Accounts](https://learning.sap.com/courses/defining-general-ledger-master-records/managing-the-basic-settings-of-a-chart-of-accounts).

| Trường | Cách hiểu | Điểm cần kiểm tra |
|---|---|---|
| Chart of accounts key | Mã định danh chart | Không trùng và đúng quy ước dự án |
| Description | Tên giải thích mục đích | Không dùng mô tả gây nhầm operating/group/country |
| Maintenance language | Ngôn ngữ gốc để duy trì tên tài khoản | Có kế hoạch dịch cho người dùng cần thiết |
| Length of G/L account number | Độ dài được xác định cho khung tài khoản | Đáp ứng danh mục và các hệ tích hợp |
| Group chart of accounts | Chart bổ sung cho mapping tập đoàn nếu dùng | Chart và group account mapping hợp lệ |
| Block/status | Kiểm soát theo chức năng của trường | Đọc help đúng release, không nhầm với block riêng từng G/L |

Trong mô hình cổ điển, số tài khoản có tối đa 10 ký tự; cách hiển thị mã số có thể có số 0 đầu theo cơ chế hệ thống. Maintenance language không phải company code currency. Tham khảo [SAP Help: Chart of Accounts List](https://help.sap.com/docs/SAP_ERP/17ec785ed2294431b933daf9a926af80/a291d7531a4d414de10000000a174cb4.html).

Không đổi độ dài tài khoản đang dùng chỉ để làm một mã hiển thị đẹp hơn. Cần xét số tài khoản đã tồn tại, giao diện, mapping và điều kiện sản phẩm hỗ trợ.

Trạng thái block của CoA không được dùng như cách thay thế phân quyền hoặc như một công tắc khóa kỳ kế toán. Phân biệt nó với block for posting tại từng G/L/company code và đọc đúng ý nghĩa của trường trước khi thay đổi.

### 4.2. Tạo hoặc sao chép có kiểm soát

Quy trình chung:

1. Xác nhận đây là hệ/client cấu hình được giao.
2. Kiểm tra chart ID dự kiến chưa được dùng cho mục đích khác.
3. Đối chiếu bảng thiết kế đã thống nhất.
4. Tạo định nghĩa mới hoặc dùng chức năng sao chép được hỗ trợ nếu phương án đã chọn.
5. Duy trì đúng các thuộc tính cần thiết.
6. Save và ghi nhận thay đổi theo workflow.
7. Mở lại chart để đọc đối chiếu toàn bộ trường liên quan.

Nếu sao chép, phải xác định phạm vi của đúng công cụ: chỉ định nghĩa chart, account groups, master data, mapping hay nội dung nào khác được xử lý. Không suy từ việc thấy một CoA ID mới rằng mọi tài khoản và thiết lập của chart nguồn đã được sao chép đầy đủ.

Không sao chép một chart của hệ demo rồi dùng ngay cho Production mà chưa đánh giá. Các tài khoản, ngôn ngữ, retained earnings và tích hợp có thể không phù hợp thiết kế doanh nghiệp.

## 5. Gán operating CoA cho company code

Trên môi trường hỗ trợ IMG, tìm activity **Assign Company Code to Chart of Accounts**, thường truy cập bằng OB62. Có thể xem assignment trong các màn hình global parameters tương ứng theo release, nhưng cần nhất quán về nguồn thay đổi.

Vai trò OB62 và quan hệ company code–CoA được giới thiệu trong [SAP Community: Chart of Accounts for Beginners](https://community.sap.com/t5/enterprise-resource-planning-blog-posts-by-sap/chart-of-accounts-for-beginners/ba-p/13577055).

Quy trình assignment:

1. Xác nhận company code đã được tạo đúng và thuộc phạm vi bài.
2. Kiểm tra operating CoA hiện tại; nếu đã có giá trị khác, tìm hiểu nguồn gốc trước khi sửa.
3. Chọn đúng operating CoA đã được định nghĩa.
4. Nếu dùng country chart, gán vào field riêng theo thiết kế; không ghi nó đè operating chart.
5. Save và ghi nhận đúng thay đổi.
6. Mở lại theo company code để đọc assignment.
7. Lập bảng kiểm tra toàn bộ các company code trong phạm vi.

| Company code | Operating CoA mong đợi | Country CoA nếu có | Kết quả readback |
|---|---|---|---|
| V100 | ZOP1 | Không dùng trong ca chính | Ghi sau khi kiểm tra |
| V200 | ZOP1 | Không dùng trong ca chính | Ghi sau khi kiểm tra |

Không nhập chart theo tên gần giống hoặc dựa vào dòng trước trong bảng. Những mã như ZOP1 và Z0P1 có thể dễ nhầm khi xem ảnh. Dùng định danh chính xác và tên mô tả để xác nhận.

Nếu cả hai company code dùng ZOP1, các đặc tính cấp chart của cùng một G/L account là dùng chung. Thay đổi tên hoặc account group cấp chart có thể ảnh hưởng nhiều đơn vị; cần xác định phạm vi tác động trước khi sửa.

## 6. Assignment không thay thế dữ liệu G/L account

Một G/L account sử dụng tại company code cần dữ liệu chung cấp chart và dữ liệu cấp company code thích hợp. SAP mô tả việc kết hợp chart segment với company code segment tại [Maintaining General Ledger Accounts](https://learning.sap.com/courses/customizing-core-settings-in-financial-accounting-in-sap-s4hana/maintaining-general-ledger-g-l-accounts).

| Cấp dữ liệu | Ví dụ thông tin | Hệ quả thực hành |
|---|---|---|
| Chart of accounts | Mã, tên, account group và các control fields chung | Dùng chung cho các company code cùng chart |
| Company code | Account currency, tax category, field status group, reconciliation account và các thuộc tính phù hợp | Phải có dữ liệu sử dụng tại từng company code |
| CO liên quan trong S/4HANA | Loại tài khoản/cost element category và điều kiện quản trị chi phí | Cần đáp ứng nghiệp vụ CO tương ứng |

Bảng chỉ nêu ví dụ, không phải ma trận đầy đủ cho mọi app hoặc release. Cấp hiển thị và phạm vi thuộc tính CO cần đọc theo chính master data của hệ đang dùng.

Một số tình huống:

- G/L có trong ZOP1 nhưng chưa mở rộng V200: chưa đủ điều kiện dùng tại V200.
- G/L có đủ V200 nhưng bị block posting ở V200: assignment CoA đúng vẫn chưa đủ để post.
- G/L có cùng số ở chart khác: không chứng minh nó thuộc operating chart của V200.
- G/L cùng chart nhưng company code currency/tax/field status khác: phải kiểm tra theo giao dịch cụ thể.

Account group kiểm soát dải số và trường khi tạo account; nó được duy trì theo chart theo mô hình tương ứng. Không gán account group cho company code như cách thay assignment CoA. Tham khảo [SAP Learning: Account Groups for G/L Accounts](https://learning.sap.com/courses/basics-of-customizing-for-financial-accounting-gl-ap-ar-in-sap-s-4hana/maintaining-general-ledger-g-l-accounts).

Retained earnings mapping cho các P&L account type cũng là điều kiện nền cần xác nhận. Loại dùng để ánh xạ retained earnings không được nhầm với G/L account type phân biệt Balance Sheet, Primary Costs/Revenue hoặc Secondary Costs trong S/4HANA.

Bài tập assignment không thay cho toàn bộ bài tạo G/L master data. Nhưng người thực hiện phải kiểm tra các tài khoản cần cho test đã được chuẩn bị đúng, nếu không kết quả lỗi có thể bị quy nhầm cho CoA assignment.

## 7. Kiểm tra liên hệ với CO và mô hình S/4HANA

Nếu nhiều company code cùng tham gia một controlling area, cùng operating CoA là điều kiện quan trọng. Phải kiểm tra thêm các điều kiện tổ chức, fiscal year, ledger/currency và quy tắc của phiên bản đang triển khai; chỉ dùng chung chart chưa chứng minh đã hoàn tất cấu hình CO.

SAP giải thích vai trò controlling area và common operating CoA tại [Describing the Organizational Units for Cost Center Accounting](https://learning.sap.com/courses/configuring-cost-center-accounting/describing-the-organizational-units-on-which-cost-center-accounting-is-based_c2f992a3-b04f-4bf0-ad28-55c5fa7fdc3b).

Một lỗi thiết kế là dùng group chart để làm cho hai company code có operating chart khác nhau “trở thành tương thích CO”. Mapping group phục vụ góc nhìn báo cáo không thay điều kiện operating chart của controlling area.

Trong S/4HANA, cost elements được tích hợp vào G/L account master. Không mang nguyên lựa chọn tạo cost element tách rời từ hướng dẫn ECC sang S/4HANA. SAP mô tả thay đổi này tại [Removal of Cost Element Accounting Customizing](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/f5d3e1005efd4e86acf9a65abf428082/f09df73ca61c4c01b71ba09f1fc0bb2e.html?q=JI44&version=2022.000).

Khi test tài khoản chi phí trong S/4HANA, kiểm tra loại tài khoản, cost element category và đối tượng nhận chi phí theo nghiệp vụ. Nếu thiếu cost center hợp lệ, lỗi đó khác lỗi company code chưa được gán chart.

Trong ECC, cost element master và bước tích hợp theo mô hình ECC phải được xử lý đúng phiên bản. Người học cần nêu rõ đang thực hành ECC hay S/4HANA để kết quả có ý nghĩa.

## 8. Phân biệt cách làm trên Public Edition

Public Edition sử dụng nội dung tài khoản được cung cấp sẵn theo scope, với operating CoA chuẩn YCOA. Nhiệm vụ triển khai thường là kiểm tra nội dung được gán, điều chỉnh hoặc bổ sung G/L account trong phạm vi được hỗ trợ và hoàn thiện mapping/reporting, thay vì tự do tạo operating CoA mới như bài IMG.

SAP nêu operating chart được cung cấp sẵn và giới hạn đổi assignment trong tài liệu Public Edition; việc đổi số tài khoản theo cơ chế được hỗ trợ không đồng nghĩa đổi operating CoA ID. Tham khảo [SAP Learning: Delivered Public Edition Chart of Accounts](https://learning.sap.com/courses/implementing-fund-accounting-in-sap-s-4hana-cloud-public-edition-public-sector-higher-education/describing-the-public-sector-chart-of-accounts_d7a41ae5-9e7f-405c-81ff-7397eafd2c14).

Không nhầm giới hạn chart với việc “không sửa được bất kỳ G/L account nào”. Public Edition có hoạt động duy trì G/L, thêm tài khoản và thay đổi thuộc tính theo điều kiện. SAP mô tả quy trình cùng các kiểm tra khi thay đổi tại [Maintaining Your Chart of Accounts](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/2ed5cc0ae5a643f7a23aa0158fdd22f5.html).

Nếu muốn thay số hoặc tên tài khoản được cung cấp, dùng quy trình renumbering được hỗ trợ và đọc điều kiện trước khi thực hiện. Nó có giới hạn thời điểm theo phát sinh, khác nhau theo loại thao tác/landscape; không phải cách đổi tùy ý một CoA đang vận hành. Xem [SAP Help: Renumbering G/L Accounts — FAQ](https://help.sap.com/docs/SAP_S4HANA_CLOUD/0fa84c9d9c634132b7c4abb9ffdd8f06/e53e3161996e426ab246dfccec032934.html).

| Nội dung | ECC/S/4HANA on-premise hoặc Private Edition | Public Edition |
|---|---|---|
| Tạo operating chart mới | Có thể thuộc thiết kế được hỗ trợ | Không áp nguyên bài OB13/OB62 |
| Operating assignment | Duy trì theo IMG và điều kiện hệ | Kiểm tra assignment của nội dung được cung cấp |
| G/L account | Công cụ master data phù hợp release | Configuration activity/app được hỗ trợ |
| Điều chỉnh số tài khoản | Theo thiết kế/chuyển đổi được hỗ trợ | Renumbering theo điều kiện sản phẩm |
| Vòng đời | CTS và quy trình dữ liệu của dự án | Theo landscape, loại đối tượng và công cụ cloud |
| Bằng chứng | Readback chart, assignment, G/L và chứng từ | Vẫn cần các lớp bằng chứng tương ứng |

Trên Public Edition, bài thực hành tương ứng là xác nhận operating CoA của company code, kiểm tra tài khoản cần dùng có đủ dữ liệu và thử luồng đã được cấu hình trong scope. Không tạo ZOP1 hoặc chạy OB62 chỉ vì phần thực hành IMG bên dưới dùng chúng.

Việc dùng SAP Best Practices ở Private Edition cũng cần được xem xét có chủ đích. SAP mô tả có thể giữ YCOA hoặc dùng CoA riêng, nhưng nếu dùng CoA riêng phải điều chỉnh các thiết lập liên quan. Không coi việc đổi assignment là tự động chuyển toàn bộ tích hợp sang chart mới. Xem [YCOA Template for SAP S/4HANA Cloud Private Edition](https://help.sap.com/docs/SAP_Best_Practices/1f2ae10b96f740759d66e695f953dd8f/94a4277b0f334c8f90d027f477a5560d.html?locale=en-US).

## 9. Tình huống cấu hình hoàn chỉnh trên môi trường IMG

### 9.1. Dữ kiện và giả định

Một môi trường học tập S/4HANA on-premise hoặc Private Edition được phép tạo CoA mới. Hai company code V100 và V200 đã được tạo nhưng chưa có dữ liệu giao dịch. Cả hai dùng VND trong các ca dưới đây và cùng cần danh mục tài khoản vận hành.

Bảng thiết kế:

| Thuộc tính | Giá trị của tình huống |
|---|---|
| Operating CoA | ZOP1 |
| Mô tả | Hệ thống tài khoản cho bài thực hành |
| Maintenance language | EN, với kế hoạch mô tả bổ sung nếu cần |
| Độ dài tài khoản | 6 ký tự số cho các tài khoản của ca |
| Company code sử dụng | V100, V200 |
| Group CoA | Chưa dùng trong ca chính |
| Country CoA | Chưa dùng trong ca chính |
| Trạng thái sử dụng | Đủ điều kiện để chuẩn bị và chạy ca test |
| Tài khoản chi phí thử | 642100 |
| Tài khoản đối ứng thử | 338800, balance sheet account cho phép thao tác của ca |
| Cost center thử | C1001 tại V100; C2001 tại V200, hợp lệ ngày test |

Các mã tài khoản chỉ phục vụ học tập, không phải danh mục kế toán pháp định hoặc đề xuất áp vào hệ thật. Các thuộc tính G/L khác, account groups, retained earnings, quyền, kỳ hạch toán và dữ liệu CO cần cho ca đã được chuẩn bị theo thiết kế.

Nếu gán cả V100 và V200 vào cùng controlling area, giả định các điều kiện còn lại của controlling area đã được xác nhận tương thích. Bài không dùng việc gán chung chart để thay toàn bộ cấu hình tổ chức CO.

### 9.2. Thực hiện định nghĩa và assignment

Thực hiện ở nguồn được giao:

1. Tạo định nghĩa ZOP1 theo các giá trị trên trong activity phù hợp.
2. Save, mở lại ZOP1 và đối chiếu mã, ngôn ngữ, độ dài, trạng thái cùng các field được sử dụng.
3. Gán V100 → ZOP1 và V200 → ZOP1 trong activity assignment.
4. Save, đọc lại từng company code; ghi rõ không dùng country chart ở ca chính.
5. Kiểm tra account group và các điều kiện nền cho việc chuẩn bị G/L.
6. Chuẩn bị chart segment của 642100, 338800 cùng company code segment cần cho giai đoạn test.
7. Ghi nhận các đối tượng cấu hình/dữ liệu và phương pháp đưa tới hệ test.

Không đánh dấu test đạt ở bước Save. Khi chuyển sang hệ kiểm thử, phải đọc lại định nghĩa, assignment và dữ liệu tài khoản tại đích.

Bảng readback có thể dùng:

| Kiểm tra | Kết quả mong đợi | Kết quả thực tế cần ghi |
|---|---|---|
| ZOP1 tồn tại | Đúng định nghĩa theo thiết kế | Sau khi đọc lại |
| V100 operating CoA | ZOP1 | Sau khi đọc lại |
| V200 operating CoA | ZOP1 | Sau khi đọc lại |
| Chart segment 642100 | Thuộc ZOP1, loại phù hợp ca chi phí | Sau khi đọc lại |
| Company segment 642100/V100 | Đủ và được phép sử dụng | Sau khi đọc lại |
| Company segment 642100/V200 | Theo giai đoạn chuẩn bị của ca | Sau khi đọc lại |
| 338800 của company code test | Đủ điều kiện làm đối ứng | Sau khi đọc lại |

Đây là kế hoạch bằng chứng, không phải kết quả đã chạy trên hệ thật.

### 9.3. Ca A — Hạch toán tại V100 và đối chiếu FI–CO

Ghi nhận một nghiệp vụ thử, bỏ qua thuế, ngoại tệ và các khoản phụ:

| Company code | Nợ | Có | Số tiền | Đối tượng CO |
|---|---|---|---:|---|
| V100 | Chi phí 642100 | Đối ứng 338800 | 1.000.000 VND | C1001 trên dòng chi phí theo thiết kế |

Kết quả mong đợi:

- Chứng từ được post trong V100, kỳ và ngày đúng.
- Hai dòng cân bằng 1.000.000 VND.
- Account 642100 và 338800 thực sự thuộc ZOP1.
- Dòng chi phí ghi nhận cho C1001 theo thiết kế CO.
- Không phát sinh số dư tại V200 chỉ vì V200 dùng cùng CoA.

Các tài khoản cần có đúng thuộc tính để ca thực hiện được; không dùng tài khoản reconciliation hoặc tài khoản chỉ cho phép automatic posting làm đối ứng manual. Nếu phát sinh lỗi field status hoặc cost center, ghi nguyên nhân cụ thể trước khi đánh giá assignment.

### 9.4. Ca B — Chứng minh thiếu company code segment

Để kiểm tra ranh giới dữ liệu, chuẩn bị giai đoạn mà 642100 đã có chart segment trong ZOP1 và dùng được ở V100, nhưng chưa được mở rộng tại V200. Các điều kiện khác cho V200 được chuẩn bị đầy đủ.

Thử sử dụng 642100 tại V200 theo app/giao dịch phù hợp. Kết quả dự kiến là chưa sử dụng được tài khoản tại V200; lưu thông báo thực tế. Không yêu cầu một message number cố định vì giao diện và release có thể khác.

Sau khi hoàn tất mở rộng 642100 tại V200 theo quy trình dữ liệu được phép, đọc lại company segment. Chạy nghiệp vụ tương đương:

| Company code | Nợ | Có | Số tiền | Đối tượng CO |
|---|---|---|---:|---|
| V200 | Chi phí 642100 | Đối ứng 338800 | 1.000.000 VND | C2001 trên dòng chi phí theo thiết kế |

Kết quả mong đợi là V200 post được và dùng C2001. Báo cáo riêng V100 thể hiện phát sinh của V100; báo cáo riêng V200 thể hiện phát sinh của V200. Khi chọn cả hai để phân tích, tổng chi phí của hai ca là 2.000.000 VND, nhưng đây là kết quả tổng hợp theo bộ lọc báo cáo, không phải số dư đã tự gộp do assignment.

Không tạo thử nghiệm thiếu dữ liệu bằng cách xóa segment đã có giao dịch trong hệ vận hành. Ca này phải được thiết kế từ đầu trong môi trường học tập hoặc dùng trạng thái dữ liệu kiểm thử được quản lý.

### 9.5. Ca C — Một số tài khoản có ở chart khác

Giả sử ZOT2 là một chart khác và có một G/L account chưa có trong ZOP1. V100 vẫn dùng ZOP1.

Việc thấy số tài khoản đó ở ZOT2 không cho phép sử dụng nó ở V100. Kiểm tra phải đi theo chuỗi V100 → ZOP1 → G/L account trong ZOP1 → dữ liệu company code V100. Không đổi assignment của V100 sang ZOT2 để làm giao dịch thử thành công.

Ca này kiểm tra hiểu biết về định danh và phạm vi. Cùng số account ở hai chart có thể có nội dung khác nhau; không so sánh chỉ bằng chuỗi số.

## 10. Kiểm chứng tích hợp MM–FI sau khi có CoA

Một CoA mới có thể có tài khoản đầy đủ nhưng chưa có account determination cần thiết. Vì vậy, sau test manual, cần một ca tích hợp đại diện cho phạm vi triển khai. Ví dụ dưới đây dùng luồng mua hàng tồn kho tại V100.

### 10.1. Điều kiện và số liệu

Giả định:

- Plant của ca thuộc V100, valuation setup phù hợp.
- Material tồn kho mới có giá 500.000 VND/đơn vị trong ca.
- Mua 10 đơn vị, nhận đủ và ghi invoice đúng 10 đơn vị cùng giá.
- Bỏ qua thuế, ngoại tệ, phụ phí và chênh lệch giá.
- Account determination cùng dữ liệu nhà cung cấp đã được xác nhận.
- Các mã G/L minh họa thuộc ZOP1 và có dữ liệu tại V100.

| Vai trò | Tài khoản minh họa |
|---|---|
| Tồn kho | 152100 |
| GR/IR | 331900 |
| Reconciliation của nhà cung cấp | 331100 |

Reconciliation account được cập nhật qua nghiệp vụ nhà cung cấp. Không post trực tiếp vào 331100 bằng manual journal chỉ để hoàn thành bảng đối chiếu.

### 10.2. Kết quả dự kiến

| Bước | Chứng từ/kết quả | Bút toán khái quát |
|---|---|---|
| PO | 10 × 500.000 = 5.000.000 VND | Thông thường chưa có bút toán FI cho PO tiêu chuẩn của ca |
| Goods receipt | Nhận 10 đơn vị, giá trị 5.000.000 VND | Nợ tồn kho 152100; Có GR/IR 331900 |
| Supplier invoice | Công nợ 5.000.000 VND | Nợ GR/IR 331900; Có nhà cung cấp, cập nhật reconciliation 331100 |
| Đối chiếu cuối ca | Tồn kho 5.000.000; GR/IR của ca cân bằng; công nợ 5.000.000 | Các chứng từ MM và FI liên kết đúng V100 |

Các điều kiện riêng của quy trình có thể tạo bút toán khác; bảng chỉ áp dụng cho giả định đã nêu. Không dùng nó để khẳng định mọi PO hoặc mọi goods movement đều không/có FI cùng cách.

Nếu hệ không xác định được tài khoản tồn kho, kiểm tra chart/khóa xác định tài khoản cùng các điều kiện valuation. Nếu tài khoản được chọn không tồn tại ở company code, kiểm tra G/L segment. Hai lỗi này khác nhau dù cùng xuất hiện trong bước goods receipt.

Nếu account determination còn tham chiếu tài khoản của chart nguồn khi sao chép thiết kế, chỉ sửa CoA assignment không đủ. Cần hoàn thiện các quy tắc tích hợp theo chart mới và kiểm chứng lại. Đây cũng là lý do tạo chart mới trong một landscape có content sẵn có chi phí triển khai lớn hơn việc khai báo một mã chart.

Một ca MM–FI thành công chỉ xác nhận phần đã chạy. Nếu scope có SD hoặc PP, lựa chọn thêm ca xác định tài khoản doanh thu/giá vốn hoặc ghi nhận chi phí sản xuất tương ứng; không suy MM đạt thì mọi tích hợp đều đạt.

## 11. Group/country mapping và reporting cần kiểm tra riêng

Nếu dự án sử dụng group hoặc country chart, thêm các ca mapping; không sửa ca chính thành một cấu hình không còn đơn giản mà vẫn giữ kết luận cũ.

Một ví dụ mapping học tập:

| Operating chart/account | Group account nếu dùng | Country account theo company code nếu dùng |
|---|---|---|
| ZOP1 / 642100 | Mã trong group chart đã xác nhận | Mã alternative tại V100 |
| ZOP1 / 152100 | Mã trong group chart đã xác nhận | Mã alternative tại V100 |

Không điền mã minh họa vào master data nếu group/country chart tương ứng chưa tồn tại hoặc quy tắc không được thiết kế. Phải kiểm tra tính đầy đủ và ý nghĩa của mapping, bao gồm cả các tài khoản chỉ dùng tại một company code.

Gán CoA không tự tạo Financial Statement Version. FSV là cấu trúc phân cấp các G/L account phục vụ báo cáo; cần định nghĩa và gán tài khoản theo nhu cầu. Tham khảo [SAP Help: Financial Statement Version](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cc1da1e1e364fadb9b1af653a9597d2/c064c2531bb9b44ce10000000a174cb4.html?locale=en-US).

Nếu số dư lên mục “Accounts Not Assigned”, trước tiên kiểm tra tài khoản/FSV/hierarchy và phạm vi báo cáo. Nó không tự chứng minh company code bị gán sai chart. SAP giải thích mục này tại [Managing Financial Statement Versions](https://learning.sap.com/courses/local-close-for-the-general-ledger/managing-financial-statement-versions_f5b7943f-3403-4db8-bb44-22e7f1d5f543).

Tương tự, đổi FSV để tài khoản hiển thị đúng không thay cách journal entry chọn G/L account. Báo cáo và ghi nhận là hai lớp cần đối chiếu nhưng không thay thế nhau.

Đối với local reporting, dùng alternative account mapping theo chức năng được hỗ trợ và xác nhận dữ liệu trước phát sinh khi có yêu cầu. Không mặc định thay mapping sau đó sẽ tự sửa mọi thông tin đã được lưu trong chứng từ hoặc mọi báo cáo lịch sử.

## 12. Tổ chức chuyển cấu hình và dữ liệu tới hệ kiểm thử

Một gói triển khai có thể cần nhiều thành phần:

| Hạng mục | Điều cần ghi nhận | Bằng chứng tại đích |
|---|---|---|
| Định nghĩa CoA | ID và thuộc tính được thay đổi | Readback đúng chart |
| Assignment company code | Company code → operating/country chart | Readback từng company code |
| Account groups/thiết lập nền | Đối tượng, phạm vi, phụ thuộc | Các giá trị cần dùng đã có |
| G/L account master data | Phần cấp chart, company code, CO liên quan và cơ chế chuyển | Từng account dùng được theo thiết kế |
| Account determination | Khóa và tài khoản mục tiêu | Ca tích hợp chọn đúng tài khoản |
| Báo cáo/mapping | Group/country/FSV nếu trong phạm vi | Giá trị và báo cáo đối chiếu |
| Dữ liệu test/quyền | BP, material, cost center, user, kỳ | Các điều kiện test sẵn sàng |

Không khẳng định mọi dữ liệu G/L luôn đi cùng Customizing hoặc luôn phải tạo bằng tay tại mỗi hệ. Phương pháp phụ thuộc đối tượng, công cụ và nền tảng. Hồ sơ phải nêu rõ phần nào được chuyển bằng cơ chế nào, phần nào chuẩn bị riêng.

Chỉ có log import thành công chưa đủ. Đọc lại ở đúng system/client/tenant, xác định đúng chart và company code rồi chạy ca Functional. Không dùng ảnh DEV để chứng minh QAS đã có dữ liệu.

Nếu dùng CTS cổ điển, quản lý task, request, release và import theo quy trình. Nếu dùng Public Edition, theo dõi loại transport/activity và đích phù hợp. Không chuyển toàn bộ lesson IMG thành hướng dẫn thao tác ở Public Edition.

Thứ tự phụ thuộc cần bảo đảm các định nghĩa và assignment cần thiết có trước khi sử dụng master data cùng giao dịch. Nếu cơ chế hỗ trợ nhập nhiều phần cùng đợt, vẫn phải xác nhận trạng thái cuối đầy đủ; không chỉ kiểm tra một request có tên “CoA”.

## 13. Chẩn đoán lỗi theo chuỗi kiểm tra

Khi tài khoản không dùng được, bắt đầu từ điều kiện cụ thể thay vì tạo một chart mới hoặc đổi assignment ngẫu nhiên.

| Hiện tượng | Kiểm tra đầu tiên | Phân loại vấn đề |
|---|---|---|
| Company code không có operating chart đúng | Assignment và trạng thái triển khai | Cấu hình tổ chức FI |
| Account không có trong chart của company code | Đúng CoA ID và chart segment | Phạm vi G/L master |
| Account có cấp chart nhưng thiếu company segment | Mở rộng đúng company code | Dữ liệu G/L cấp company |
| Account bị chặn | Block tại chart/account/company theo help thực tế | Trạng thái sử dụng |
| Post lỗi cost center | Loại G/L, thuộc tính CO, đối tượng/hiệu lực | FI–CO và dữ liệu liên quan |
| Goods receipt không xác định được account | Khóa account determination, chart, valuation | Tích hợp MM–FI |
| Supplier posting chọn sai reconciliation | BP/supplier company data và G/L liên quan | Subledger–G/L |
| Báo cáo sai vị trí account | FSV/hierarchy/mapping và bộ lọc | Reporting |
| Hai company code không gán được chung CO area | Operating CoA và các điều kiện tổ chức khác | Thiết kế FI–CO |
| Nguồn đúng nhưng đích thiếu | Gói, cơ chế dữ liệu, phiên bản, đúng client | Vòng đời chuyển |

Một tài khoản cùng số ở chart khác không phải bằng chứng account đã được tạo đúng. Một CoA cùng mô tả nhưng khác ID không phải cùng chart. Một tài khoản có thể post ở V100 không chứng minh post được ở V200.

Khi báo lỗi, ghi company code, CoA ID, G/L account, hệ/client, giao dịch/app, ngày hạch toán, thông báo đầy đủ và dữ liệu liên quan. Câu “không post được tài khoản” thiếu thông tin để phân biệt assignment với master data.

Không sửa trực tiếp bảng cấu hình hoặc G/L để vượt lỗi. Dùng activity/app được hỗ trợ và xác định nguyên nhân. Với company code đã có phát sinh, mọi thay đổi nền cần được xem như công việc có tác động dữ liệu, không phải thử-sai trên một field.

## 14. Bài tập thực hành độc lập

### Đề bài

Một hệ S/4HANA Private Edition dùng IMG có company code A100 và A200 mới tạo, chưa có giao dịch. Thiết kế yêu cầu cả hai dùng operating chart ZC01. Chart này dùng tài khoản 6 ký tự số và chưa dùng group/country chart.

Dữ kiện hiện tại:

- ZC01 đã được tạo và đọc lại đúng thuộc tính.
- A100 được gán ZC01.
- A200 đang được gán ZC02 do sao chép company code từ mẫu.
- G/L 650100 có chart segment trong ZC01 và company segment A100.
- G/L 650100 cũng tồn tại trong ZC02 nhưng mang nội dung khác.
- Một người cho rằng chỉ cần đổi mô tả ZC02 thành giống ZC01.
- Nhóm muốn đưa A100 và A200 vào một controlling area nhưng mới kiểm tra mã CoA.
- Sau khi điều chỉnh assignment đúng thiết kế trong môi trường lab, nhóm chưa mở rộng 650100 sang A200.
- Báo cáo dùng FSV chưa gán 650100 vào node cần thiết.

Hãy trả lời:

1. Phân biệt lỗi assignment, lỗi G/L segment và vấn đề reporting.
2. Vì sao đổi mô tả ZC02 không giải quyết yêu cầu?
3. Lập thứ tự xử lý trước khi test hạch toán A200.
4. Nêu các điều kiện cần xác nhận thêm cho controlling area.
5. Thiết kế ca chứng minh hai company code dùng chung chart nhưng giữ số dư riêng.
6. Viết bằng chứng tối thiểu phải có để bàn giao.

Bài phụ độc lập: một nhóm Public Edition muốn tạo chart ZNEW và thay assignment YCOA bằng OB62 theo tài liệu IMG. Hãy xác định điểm không phù hợp và đề xuất cách phân tích nhu cầu đổi mã tài khoản hoặc bổ sung tài khoản mà không giả định có thể thay operating chart.

### Gợi ý tự đối chiếu

A200 → ZC02 là sai assignment so với thiết kế. Tồn tại 650100 trong ZC02 không thay chart segment cần có ở ZC01. Sau khi assignment đúng, thiếu company segment A200 của 650100 vẫn là điều kiện riêng phải hoàn tất.

Đổi mô tả không đổi ID, quan hệ tài khoản, master data hoặc assignment. Hai CoA có tên giống vẫn là hai đối tượng khác nhau. Phải dùng đúng ZC01 theo thiết kế được giao.

Thứ tự hợp lý là xác nhận A200 chưa có phát sinh và phạm vi lab; điều chỉnh assignment bằng activity được hỗ trợ; đọc lại; mở rộng dữ liệu G/L cần dùng tại A200; xác nhận quyền, kỳ, tài khoản đối ứng, thuộc tính CO và dữ liệu test; hoàn thiện mapping báo cáo trong phạm vi; chạy ca và đối chiếu.

Cùng chart là điều kiện quan trọng cho common controlling area nhưng chưa đủ. Cần kiểm tra fiscal-year cùng các điều kiện ledger/currency/tổ chức được phiên bản hỗ trợ, cũng như company code và CO master data đầy đủ. Không thêm group chart để che việc operating chart không tương thích.

Có thể post ca 700.000 VND tại A100 và ca 900.000 VND tại A200 vào cùng vai trò tài khoản với đối ứng hợp lệ, sau đó lọc riêng company code. A100 có phát sinh 700.000, A200 có 900.000; báo cáo chọn cả hai có tổng 1.600.000 nhưng vẫn truy vết riêng. Các con số là hai ca độc lập, không phải giao dịch cross-company.

Bằng chứng cần định nghĩa ZC01, assignment từng company code, account segment đúng chart/company, trạng thái CO và điều kiện test, chứng từ cùng bút toán, bộ lọc báo cáo và FSV/mapping nếu có trong phạm vi.

Ở bài Public Edition, không áp OB13/OB62 như đường tự do tạo và gán chart mới. Trước hết xác định nhu cầu thực: thêm account, thay số/tên theo renumbering, dùng alternative chart hay cấu trúc báo cáo. Sau đó đọc khả năng và điều kiện đúng release/landscape, dùng activity/app được hỗ trợ. Phải phân biệt đổi số tài khoản với đổi operating CoA ID.

## 15. Tiêu chí hoàn tất cấu hình CoA và assignment

Một hạng mục đủ cơ sở bàn giao khi:

- CoA đúng loại, đúng định danh và thuộc tính theo thiết kế.
- Mỗi company code trong phạm vi có đúng operating assignment; group/country chart nếu dùng được cấu hình và mapping đúng.
- Các G/L account dùng cho quy trình có đủ dữ liệu tại chart và company code.
- Điều kiện CO, account determination và báo cáo liên quan được phân công, xác nhận trong phạm vi.
- Nội dung đã tới đúng môi trường và được đọc lại.
- Có ca hạch toán cùng đối chiếu chứng từ/bút toán chứng minh kết quả.

CoA assignment đặt khung cho việc dùng tài khoản, còn tính đúng của quy trình cần được chứng minh qua dữ liệu và giao dịch. Người SAP Functional phải giữ được chuỗi liên hệ từ chart, company code và G/L master tới bút toán FI cùng tác động MM/SD/PP/CO/logistics, thay vì dừng ở thông báo Save thành công.
