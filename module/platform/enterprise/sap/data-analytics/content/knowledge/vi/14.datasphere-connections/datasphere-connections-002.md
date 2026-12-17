# Kiểm tra điều kiện mạng và thành phần kết nối cần có

> **Trọng tâm bài học:** Lập hồ sơ chứng minh đúng thành phần và từng đoạn kết nối cho đường lấy dữ liệu Datasphere đã chọn, rồi đối chiếu chứng từ sau cổng kỹ thuật. **Nguyên tắc cốt lõi:** Gắn bằng chứng với đúng source–feature, tenant, route, danh tính và thời hiệu; trạng thái Connected hay một tổng tiền khớp không thay thế các cửa còn thiếu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt điều kiện của replication flow, remote table và các đường dùng khác trước khi chọn Cloud Connector hoặc Data Provisioning Agent.
- Tách định danh tenant, subaccount, location và đối tượng nguồn khỏi tên hiển thị của connection.
- Đọc bằng chứng DNS, tuyến mạng, proxy, trust và danh tính theo đúng bên chịu trách nhiệm.
- Khoanh vùng một lỗi mà không suy rằng mọi lỗi đều do firewall, certificate hoặc quyền người dùng.
- Đối chiếu khóa dòng, số chứng từ và amount theo currency sau khi đường đọc được xác nhận.
- Bàn giao phần đã biết, phần chưa thử và điều kiện thử lại, không biến phép tính fixture thành nghiệm thu vận hành.

Một connection đã lưu, một Cloud Connector hiện trạng thái kết nối hoặc một Data Provisioning Agent có trong danh sách chưa chứng minh rằng báo cáo sẽ đọc đúng chứng từ. Trước khi dựng mô hình Datasphere, cần biết **đường đọc nào được hỗ trợ, thành phần nào thực thi nó, bằng chứng mạng thuộc đoạn nào và số liệu cuối đường có đúng phạm vi hay không**.

Bài thuộc chương **Kết nối Datasphere** của SAP Data Analytics. Mục tiêu là lập và đọc một hồ sơ sẵn sàng kết nối, không phải cài phần mềm mạng hay mở rộng truy cập. Mọi hệ thống, tài khoản, chứng từ, trạng thái chạy và mã bằng chứng trong bài đều giả lập; không có kết nối SAP thật được thực hiện.

## 1. Chốt phạm vi trước khi hỏi “mạng đã thông chưa?”

### 1.1. Đơn vị kiểm tra là một đường đọc đầy đủ

Trong bài, một đường đọc có định danh:

`tenant + space + connection type + feature + provisioning option + source object/version + effective identity + snapshot`.

Hai connection cùng tên `ERP_QA` nhưng khác tenant hoặc khác feature không phải cùng một bằng chứng. Một kết quả kiểm từ máy người dùng cũng không tự mô tả được đường đi của một thành phần chạy ngoài máy đó.

| Cần chốt | Ví dụ tổng hợp của bài | Không được suy từ |
|---|---|---|
| Môi trường đích | Tenant `DSP_QA`, database space `FIN_IN` | Tên project hoặc URL được nhớ từ lần trước |
| Nguồn | `SRC_QA`, SAP S/4HANA on-premise giả lập | Tên connection có chữ SAP |
| Đường A | `R_CC`, replication flow đã được chọn trong thiết kế | Việc một remote table khác từng đọc được |
| Đường B | `R_DP`, remote tables qua SDI/DP Agent, phương án so sánh có điều kiện | Việc đường A có tunnel hoạt động |
| Đối tượng | `LAB_DOC_V1`, contract học tập, không phải tên CDS SAP chuẩn | Một bảng cùng tên ở schema khác |
| Persona | `U_A` hoặc `U_AB`, phạm vi được duyệt độc lập | Người đang mở trình duyệt |
| Dữ liệu | `S1`, mốc nguồn 09:00 ngày 17/12/2026, UTC+7 | Giờ tạo connection hoặc giờ mở báo cáo |

`LAB_DOC_V1` chỉ là đối tượng tượng trưng để người học kiểm hợp đồng. Không dùng tên này để tìm bảng trong một hệ thống thực. Việc chọn object SAP có hỗ trợ extraction, federation hay delta là một cửa riêng, do chủ nguồn xác nhận bằng tài liệu đúng release và interface.

[SAP — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US) phân loại khả năng theo connection type và feature. Bởi vậy, hồ sơ phải ghi feature cần dùng; không lấy trạng thái của một tính năng để xác nhận tất cả tính năng của connection.

### 1.2. Những gì người học được và không được làm

Trong bài này, người học chỉ đọc dữ liệu tổng hợp và các phiếu xác nhận do quản trị viên giả lập cung cấp. Oracle JavaScript phía sau chỉ tính trên hằng số, không có thư viện kết nối, HTTP, DNS, đọc file, lấy biến môi trường hoặc truy cập kho credential.

Trong sandbox thật được phê duyệt, thao tác validation hoặc đọc mẫu phải nằm trong kế hoạch được giao, trên đúng object và danh tính đã cấp. Bài **không yêu cầu** người học:

- Dò host hoặc port, thử dải địa chỉ, suy endpoint từ quy tắc tên hoặc tìm đường truy cập khác.
- Thay firewall, proxy, allowlist, system mapping, certificate trust hoặc cấu hình xác thực.
- Bỏ kiểm certificate, hạ mức mã hóa, dùng tài khoản rộng hơn hoặc lấy secret từ đồng nghiệp.
- Truy vấn thêm object ngoài kế hoạch để xác định tài khoản “thấy được tới đâu”.
- Thu toàn bộ log, trace hoặc cấu hình nội bộ rồi gửi ra ngoài.

Nếu phiếu thiếu thông tin, đầu ra đúng là **chưa đủ bằng chứng**, không phải một loạt phép thử tự phát. Quản trị viên chịu trách nhiệm xác nhận cấu hình hạ tầng; người làm dữ liệu chịu trách nhiệm nối bằng chứng đó với đúng sản phẩm dữ liệu và phép đối chiếu.

## 2. Chọn thành phần theo feature, không theo thói quen

### 2.1. Cloud Connector và DP Agent không thay thế nhau theo tên gọi

[Preparing Data Provisioning Agent Connectivity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/preparing-data-provisioning-agent-connectivity-f1a39d1.md) mô tả DP Agent là thành phần ngoài Datasphere, chứa adapter và kết nối tới Datasphere bằng JDBC trong các đường SDI. Phải kiểm đúng adapter và tenant; việc có agent không tự xác nhận object nguồn hoặc quyền dữ liệu.

[Preparing Cloud Connector Connectivity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/preparing-cloud-connector-connectivity-35141e7.md) mô tả Cloud Connector cho những trường hợp hỗ trợ tương ứng. Không diễn giải “có Cloud Connector” thành “mọi connection đều cần nó” hoặc “mọi feature đã sẵn sàng”. Luôn đối chiếu thêm trang của chính connection type đang dùng.

| Câu hỏi | Đường `R_CC` trong case | Đường `R_DP` trong case |
|---|---|---|
| Feature đang đánh giá | Replication flow từ nguồn on-premise giả lập | Remote tables theo phương án SDI có điều kiện |
| Thành phần cần có bằng chứng | Cloud Connector, liên kết đúng subaccount/location và mapping của đường đã chọn | DP Agent gắn đúng tenant, adapter tương ứng và đường nguồn của adapter |
| Bằng chứng không đủ | Một tunnel khác hoặc một location khác hiện Connected | Một agent khác hoặc adapter khác đã đăng ký |
| Cửa dữ liệu sau kết nối | Object, snapshot, khóa, currency và phạm vi persona | Các cửa giống hợp đồng, nhưng phải thu riêng cho đường B |
| Kết luận được phép từ phiếu trên giấy | Thiết kế có hoặc chưa đủ điều kiện để chuẩn bị lượt thử | Phương án B có hoặc chưa có căn cứ; không tự thay A bằng B |

Case không khẳng định SDI là lựa chọn mặc định cho hệ thống SAP S/4HANA mới. [Prepare Connectivity to SAP S/4HANA On-Premise](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/prepare-connectivity-to-sap-s-4hana-on-premise-8de01dd.md) tách prerequisite theo feature; tài liệu hiện hành phân biệt đường ABAP SQL service cho federation với đường SDI/ABAPAdapter có ngữ cảnh legacy. Phải chọn theo release, object và mục đích đã được chủ nguồn chấp thuận.

### 2.2. Ba phản ví dụ ngăn suy luận quá rộng

1. **Remote table không đồng nghĩa luôn DP Agent.** Trang [SAP HANA Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-hana-connections-e6b63f1.md) phân biệt lựa chọn provisioning và điều kiện on-premise/cloud. Một đường SAP HANA on-premise qua SDA/Cloud Connector không được đánh giá bằng checklist SDI thuần túy.
2. **Cùng Generic OData nhưng khác feature có prerequisite khác.** [Prepare Connectivity for Generic OData](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/prepare-connectivity-for-generic-odata-d9c43a2.md) tách remote tables và data flows. Không mặc định một OData nội bộ qua Cloud Connector đáp ứng mọi đường remote table; cũng không tự đưa dịch vụ nội bộ ra công khai để vượt một điều kiện sản phẩm.
3. **Model import có thể cần nhiều cửa hơn đọc dữ liệu.** Khả năng metadata, đường tunnel và điều kiện nguồn phải được xác minh riêng theo loại import. Không biến một lần đọc mẫu thành bằng chứng metadata, dependencies và mô hình ngữ nghĩa đều được hỗ trợ.

Ba ví dụ này dùng để chọn đúng tài liệu, không cung cấp cấu hình thay thế. Nếu tổ hợp yêu cầu không được hỗ trợ, quyết định là sửa thiết kế hoặc thu hẹp phạm vi với chủ sản phẩm, không lách qua một bảng nội bộ hay cơ chế xác thực khác.

### 2.3. Phiếu source–feature tối thiểu

| Trường | Nội dung cần có trong hồ sơ | Trạng thái nếu thiếu |
|---|---|---|
| Source/release | Loại sản phẩm, release hoặc thông tin đủ để tra prerequisite | `UNKNOWN_SOURCE_SUPPORT` |
| Object/interface | Đối tượng được duyệt và cách exposure tương ứng | `UNKNOWN_OBJECT_SUPPORT` |
| Feature/mode | RF initial/delta, remote access hoặc mode cụ thể khác | `UNKNOWN_FEATURE` |
| Provisioning option | Đường thực sự được chọn; không chỉ tên connection | `UNKNOWN_ROUTE` |
| Component/version | Thành phần, adapter/driver nếu có, tình trạng được hỗ trợ | `UNKNOWN_COMPONENT` |
| Identity/policy | Tham chiếu danh tính nguồn và giới hạn dữ liệu, không kèm secret | `UNKNOWN_IDENTITY` |
| Owner | Người xác nhận nguồn, hạ tầng, trust và vận hành | `NO_ACCOUNTABLE_OWNER` |

Không tự điền số phiên bản tối thiểu bằng trí nhớ. Các nguồn, adapter, authentication type và loại space có thể áp dụng điều kiện khác nhau. Nếu một điều kiện cần SAP Note hoặc PAM mà người học chưa được phép đọc, ghi phần chưa xác minh và đầu mối có quyền, không đoán nội dung phía sau trang đăng nhập.

## 3. Đọc bản đồ mạng theo từng đoạn và từng danh tính

### 3.1. Sơ đồ trách nhiệm, không phải bản vẽ triển khai

```mermaid
flowchart TD
    C["Contract nguồn, feature và persona"] --> R{"Đường được duyệt?"}
    R -->|"R_CC"| S["Phiếu subaccount và location đúng tenant"]
    S --> M["Phiếu mapping và tài nguyên nguồn được phép"]
    M --> N["Bằng chứng tuyến và trust cho từng đoạn"]
    R -->|"R_DP"| A["Phiếu DP Agent, tenant và adapter"]
    A --> D["Bằng chứng agent tới Datasphere và agent tới nguồn"]
    D --> N
    N --> I["Danh tính hiệu lực và object nguồn đã duyệt"]
    I --> V["Validation đúng feature trong lượt được phép"]
    V --> K["So khóa, amount, currency và snapshot mẫu"]
    K --> G{"Đủ bằng chứng cả kỹ thuật và dữ liệu?"}
    G -->|"Chưa"| X["Giữ ngoại lệ, chuyển đúng chủ phụ trách"]
    G -->|"Có"| H["Kết luận giới hạn cho đúng route và RUN_ID"]
```

Các mũi tên là thứ tự lập luận. Chúng không mô tả đầy đủ cổng, giao thức hay vị trí mã hóa của một tenant. Bản triển khai thực phải do nhóm hạ tầng xác nhận theo tài liệu của đúng route, không sao chép sơ đồ này thành cấu hình mạng.

### 3.2. Cloud Connector: kiểm bốn liên kết trong hồ sơ

Dựa trên [Configure Cloud Connector](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/configure-cloud-connector-f289920.md), bộ bằng chứng cần nối được subaccount Datasphere, location, mapping và tài nguyên cho phép. Subaccount tự tạo cho tenant Datasphere không được nhầm với subaccount nơi provision dịch vụ BTP. Người học chỉ ghi tham chiếu đã được quản trị viên xác nhận; không cần credential của Cloud Connector.

Trong case, phiếu `CC-E01` ghi:

| Thuộc tính phiếu giả lập | Giá trị | Cách dùng |
|---|---|---|
| Tenant đích | `DSP_QA` | So với tenant trong contract, không với tên cửa sổ |
| Tham chiếu account | `ACCREF_DSP_QA` | Quản trị viên đã xác nhận nguồn thông tin đúng tenant |
| Location ID dự kiến | `LOC_QA_01` | So nguyên giá trị được duyệt, kể cả ý nghĩa default nếu dùng |
| Mapping nguồn | `MAP_SRC_QA_RFA` | Trỏ tới route nguồn của R_CC, không phải mapping metadata khác |
| Endpoint | `ENDPOINTREF_RFA` | Chỉ mã tham chiếu, không phải host để thử kết nối |
| Resource scope | `RESREF_RFA_V1` | Phạm vi đã được chủ nguồn duyệt cho feature |
| Người xác nhận | `NETWORK_OWNER_QA` | Đầu mối giả lập có trách nhiệm |
| Hiệu lực | Đến 11:00 UTC+7 ngày 17/12/2026 | Không lấy xác nhận hết hạn để kết luận hiện tại |

Tình huống: dashboard connector hiện Connected nhưng connection R_CC dùng `LOC_QA_02`. Phiếu chỉ phê duyệt `LOC_QA_01`. Kết luận là **không khớp route**, chưa phải “nguồn SAP đang sập”. Không thử ngẫu nhiên từng location để tìm một đường chạy được. Gửi phần mismatch tối thiểu cho người phụ trách xác nhận lại.

### 3.3. DP Agent: tách đường tới tenant và đường tới nguồn

Phiếu `DPA-E01` phải trả lời ba câu khác nhau: agent có đúng tenant không, adapter cần cho route B đã sẵn sàng chưa và đường từ agent đến nguồn có bằng chứng phù hợp không. Một trạng thái Connected ở phía Datasphere không tự chứng minh quyền hoặc khả năng đọc nguồn.

Một ví dụ trên giấy:

| Thành phần | Quan sát tổng hợp | Kết luận trong case |
|---|---|---|
| Agent `AG_QA_01` | Gắn `DSP_QA` | Khớp định danh tenant của B |
| Adapter yêu cầu | Có trong manifest được quản trị viên xác nhận | Qua cửa định danh adapter, chưa qua cửa dữ liệu |
| Phiếu tới Datasphere | `NETREF_DP_DSP`, còn hiệu lực | Chỉ áp dụng đoạn agent–tenant của B |
| Phiếu tới nguồn | Chưa có xác nhận | B chưa đủ điều kiện đề nghị lượt thử |
| Validation feature B | Chưa thực hiện | Không suy từ A hoặc từ trạng thái agent |

Theo tài liệu DP Agent đã dẫn, một agent gắn một tenant Datasphere. Hồ sơ QA/production phải có định danh rõ; không chuyển agent giữa tenant như một cách xử lý nhanh lỗi connection. Bài không thực hiện đăng ký, kết nối hay chuyển agent.

### 3.4. DNS, proxy và allowlist: ghi phía quan sát

DNS là việc ánh xạ tên theo ngữ cảnh nơi thực thi; proxy hoặc NAT có thể khiến phía nhận thấy địa chỉ khác máy nội bộ. Trong bài, đây là lý do yêu cầu **bằng chứng từ đúng đoạn**, không phải yêu cầu người học chạy lệnh thăm dò.

| Câu mô tả mơ hồ | Câu hỏi đúng cho chủ hạ tầng | Bằng chứng chấp nhận trong case |
|---|---|---|
| “Máy tôi mở được trang nguồn” | Thành phần thực đọc dữ liệu ở đâu; phiếu đó có cùng đường không? | Mã phiếu xác nhận từ nơi chạy thành phần, không từ laptop |
| “Đã thêm IP rồi” | Danh sách phía nguồn hay phía Datasphere; áp dụng client/proxy nào? | Scope, phía áp dụng, route và hiệu lực của phiếu |
| “Tên host đúng” | Giá trị ở connection được đối chiếu với endpoint reference/mapping nào? | Hai tham chiếu cùng contract version |
| “Proxy đã thông” | Đoạn nào qua proxy, ai xác nhận và có thay đổi từ lần trước không? | Chủ tuyến và thời điểm xác nhận, không cần cấu hình bí mật |
| “Mạng hoàn toàn tốt” | Những đoạn nào đã có chứng cứ; phần nào chưa quan sát được? | Danh sách hữu hạn các cửa đã xác nhận và giới hạn |

[Manage IP Allowlist](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/manage-ip-allowlist-a3c2145.md) phân biệt các danh sách áp dụng cho client và Cloud Connector ở những trường hợp phù hợp. Với client kết nối trực tiếp database, tài liệu xét địa chỉ public của client/proxy, không phải tùy ý lấy IP riêng của máy. Điều này không cho phép tự mở rộng dải; nhóm mạng quyết định phạm vi tối thiểu đã duyệt.

Hồ sơ cần phân biệt allowlist tại nguồn với allowlist tại Datasphere. Hai hướng không hoán đổi nhau. Không sao chép địa chỉ từ một tài liệu cũ, vùng khác hoặc tenant khác vào yêu cầu thay đổi. Bài không liệt kê host, port hay dải IP thực để tránh biến phiếu học tập thành chỉ dẫn vận hành ngoài phạm vi.

## 4. Kiểm trust và identity mà không lấy secret

### 4.1. Mã hóa, trust server và xác thực client là ba việc

Một kết nối có mã hóa không tự chứng minh đang nói chuyện với đúng endpoint. Một chứng thư server được tin cậy cũng không cho biết tài khoản được đọc những dòng nào. Cần đặt mỗi bằng chứng vào đúng cửa của nó.

[Manage Certificates](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/manage-certificates-46f5467.md) phân biệt mục đích TLS Server với X.509 Client cho Open SQL. Bài chỉ dùng xác nhận trust phù hợp với route; không nhập certificate, lấy private key hoặc suy rằng mọi kiểu connection dùng cùng trust store.

| Cửa | Cần xác nhận | Không được thay bằng |
|---|---|---|
| Bảo vệ đường truyền | Chính sách giao thức/mã hóa được duyệt cho từng đoạn | Chữ “secure” trong tên connection |
| Trust server | Endpoint đúng, chứng thư/chuỗi tin cậy và hiệu lực được chủ PKI xác nhận | Việc người dùng đã đăng nhập Datasphere |
| Danh tính nguồn | Tham chiếu identity thực thi của route, còn hiệu lực | Tên người mở workbook hoặc tạo connection |
| Quyền object | Đọc object/version trong kế hoạch | Việc đăng nhập nguồn thành công |
| Chính sách dòng | Phạm vi A100 hoặc A100/B200 trong hợp đồng | Bộ lọc màn hình công ty |

Không đưa nguyên certificate, key, token, password hoặc chuỗi kết nối có secret vào phiếu bàn giao. Một phiếu đủ dùng chỉ cần mã bằng chứng, mục đích, endpoint reference, khoảng hiệu lực, người xác nhận và trạng thái. Nếu xác minh trust cần công cụ quản trị, chuyển chủ PKI thay vì đề nghị người dùng gửi file khóa.

### 4.2. Không áp một công thức TLS cho mọi đoạn

Ở route khác nhau, điểm kết thúc TLS và nơi kiểm trust có thể khác. Ví dụ, SAP HANA qua DP Agent và SAP HANA qua SDA/Cloud Connector có điều kiện SSL khác trong tài liệu connection. Vì vậy, chỉ một dòng “đã upload certificate vào Datasphere” chưa mô tả trọn route B.

Một lỗi trust là cổng dừng. Không đặt tùy chọn bỏ validation certificate, đổi endpoint sang tên không được duyệt, sửa đồng hồ máy hoặc hạ giao thức để làm test xanh. Những hành động đó thay điều kiện kiểm thử và có thể phá mục tiêu bảo vệ; không phải bằng chứng khắc phục nguyên nhân.

Trong case, `PKI-E01` được giả định đã xác nhận trust cho `ENDPOINTREF_RFA` đến 11:00. Nếu phiếu lại gắn `ENDPOINTREF_RFB`, route A vẫn **chưa xác minh** dù tên người ký giống nhau. Nếu certificate được thay, cần kiểm lại phạm vi ảnh hưởng theo kế hoạch thay đổi, không chỉ giữ một ảnh chụp xanh từ trước.

### 4.3. Dữ liệu đúng tổng vẫn có thể sai identity

Hợp đồng U_A chỉ cho A100. U_AB cho A100/B200. Nếu route thử dùng identity U_AB rồi lọc A100 tại client, tổng có thể đúng U_A nhưng chưa chứng minh U_A được thực thi đúng quyền. Hai persona phải có hai lượt riêng, mỗi lượt ghi effective identity hoặc xác nhận tối thiểu tương ứng từ người quản trị được phép.

Các mã U_A/U_AB trong bài là nhãn chính sách. Không khẳng định nguồn tự có row security theo mã công ty như fixture. Triển khai thật phải nói chính sách được thực thi ở đâu, bởi cơ chế nào và trên đường nào. Kết nối ingestion có thể dùng danh tính kỹ thuật khác người xem; kết quả ingestion không thay nghiệm thu danh tính ở lớp tiêu thụ.

Nếu thấy dòng ngoài phạm vi, dừng đọc thêm và giữ bằng chứng tối thiểu. Không lấy tài khoản rộng hơn để “so cho chắc”, không tự xem dữ liệu của công ty ngoài scope và không chia sẻ file sai phạm vi cho cả nhóm dự án.

## 5. Fixture NET-02: số liệu dùng để kiểm sau cổng kết nối

### 5.1. Hợp đồng dữ liệu

Fixture có 14 dòng ở snapshot `S1`. Tất cả mang `SOURCE=SRC_QA`, `LEDGER=0L`, `SNAPSHOT=S1`; trừ L14, client là `100`. L14 thuộc client `200`. Các cột trong bảng là hợp đồng học tập, không phải mô tả bảng SAP chuẩn.

- Phạm vi nghiệp vụ: client 100, năm tài chính 2026, kỳ 011, `POSTED`.
- U_A: chỉ A100; U_AB: A100 và B200. C300 ngoài phạm vi cả hai.
- Khóa dòng: SOURCE/CLIENT/LEDGER/COMPANY/FY/DOCUMENT/ITEM.
- Khóa chứng từ: bỏ ITEM khỏi khóa dòng; không đếm riêng DOCUMENT khi mã lặp giữa công ty.
- Amount có dấu, hai chữ số thập phân; NET và COST cùng transaction currency của từng dòng.
- Không có chuyển đổi tiền. Không cộng USD/EUR hoặc bù delta hai currency.
- Snapshot S1 có `SOURCE_AS_OF=2026-12-17T09:00:00+07:00`; giờ xem 09:30 cùng ngày. Tuổi nguồn là 30 phút.
- Dung sai kiểm giá trị của fixture là 0 cent theo từng khóa; không tự đặt ngưỡng phần trăm.

| ID | CLIENT | COMPANY | FY | PERIOD | STATE | DOCUMENT | ITEM | CURRENCY | NET | COST |
|---|---|---|---:|---|---|---|---|---|---:|---:|
| L01 | 100 | A100 | 2026 | 011 | POSTED | D100 | 10 | USD | 1000.00 | 650.00 |
| L02 | 100 | A100 | 2026 | 011 | POSTED | D100 | 20 | USD | 250.00 | 150.00 |
| L03 | 100 | A100 | 2026 | 011 | POSTED | D101 | 10 | USD | -100.00 | -60.00 |
| L04 | 100 | A100 | 2026 | 011 | POSTED | D102 | 10 | USD | 0.00 | 0.00 |
| L05 | 100 | A100 | 2026 | 011 | POSTED | D103 | 10 | EUR | 300.00 | 210.00 |
| L06 | 100 | A100 | 2026 | 011 | POSTED | D104 | 10 | EUR | 80.00 | 50.00 |
| L07 | 100 | B200 | 2026 | 011 | POSTED | D100 | 10 | USD | 700.00 | 420.00 |
| L08 | 100 | B200 | 2026 | 011 | POSTED | D105 | 10 | USD | -50.00 | -30.00 |
| L09 | 100 | B200 | 2026 | 011 | POSTED | D106 | 10 | EUR | 120.00 | 72.00 |
| L10 | 100 | C300 | 2026 | 011 | POSTED | D107 | 10 | USD | 900.00 | 540.00 |
| L11 | 100 | A100 | 2026 | 011 | DRAFT | D108 | 10 | USD | 400.00 | 240.00 |
| L12 | 100 | A100 | 2025 | 011 | POSTED | D109 | 10 | USD | 200.00 | 120.00 |
| L13 | 100 | A100 | 2026 | 012 | POSTED | D110 | 10 | USD | 50.00 | 30.00 |
| L14 | 200 | A100 | 2026 | 011 | POSTED | D111 | 10 | USD | 600.00 | 360.00 |

L04 bằng 0 vẫn là một dòng/chứng từ hợp lệ. L07/D100 khác công ty với L01–L02/D100 nên không bị gộp thành cùng chứng từ. Các dòng L10–L14 giúp phát hiện điều kiện sai; chúng không phải lời mời truy xuất thêm dữ liệu thật ngoài phạm vi.

### 5.2. Bộ số kiểm soát độc lập

| Persona / currency | Dòng | Chứng từ trong currency | NET | COST | MARGIN |
|---|---:|---:|---:|---:|---:|
| U_A / USD | 4 | 3 | 1150.00 | 740.00 | 410.00 |
| U_A / EUR | 2 | 2 | 380.00 | 260.00 | 120.00 |
| U_AB / USD | 6 | 5 | 1800.00 | 1130.00 | 670.00 |
| U_AB / EUR | 3 | 3 | 500.00 | 332.00 | 168.00 |

Toàn phạm vi U_A là **6 dòng/5 chứng từ**, U_AB là **9 dòng/8 chứng từ**. Đếm chứng từ theo currency ở bảng trên có thể cộng được trong riêng fixture này vì mỗi chứng từ chỉ có một currency. Không biến tính chất đó thành quy tắc chung của mọi nguồn SAP.

Tự tính U_A/USD: NET = 1000 + 250 − 100 + 0 = 1150; COST = 650 + 150 − 60 + 0 = 740. Phần riêng U_AB là L07–L09, thêm USD 650/390 và EUR 120/72. Chênh giữa hai persona phải giải thích bằng đúng tập khóa đó, không chỉ bằng phép trừ hai tổng.

| Bằng chứng | Kết quả kỳ vọng | Điều chưa chứng minh |
|---|---|---|
| Tập khóa U_A | L01–L06, mỗi khóa một lần | Network runtime hoặc effective identity thật |
| Tập khóa U_AB | L01–L09, mỗi khóa một lần | Quyền của mọi người dùng ngoài hai persona |
| Tổng USD/EUR | Khớp bảng trên | Độ đầy đủ của kết quả theo khóa nếu chưa so chi tiết |
| Tuổi nguồn S1 tại 09:30 | 30 phút | Latency sản xuất, p95/p99 hoặc SLA |
| Metadata object | Cùng LAB_DOC_V1/S1 trong case | Tính được hỗ trợ của một CDS SAP chưa định danh |

### 5.3. Những biến thể cùng tổng nhưng không được chấp nhận

- **Mất L04:** U_A còn 5 dòng/4 chứng từ; mọi tổng tiền giữ nguyên. Đây là lỗi độ phủ, chưa có căn cứ quy do mạng, quyền hay phép lọc.
- **Bù trừ:** riêng NET L01 tăng 10 và L02 giảm 10. Tổng USD giữ 1150 nhưng abs delta là 20 USD. Phải giữ hai khóa lỗi, không gộp thành delta 0.
- **Sai phạm vi:** thêm L10/C300 vào output U_A làm xuất hiện một dòng ngoài scope. Oracle phải ghi FAIL thừa khóa, không lọc C300 khỏi observed để làm bảng trông đúng. Việc dữ liệu thừa làm tăng hay không làm tăng net không thay quyết định về phạm vi.
- **Sai currency:** đổi riêng currency L05 thành USD mà không chuyển số. Đúng số dòng không làm thay đổi đó hợp lệ; delta phải được phân loại thuộc tính, không trộn tiền để so.

Các ca là độc lập. Không cộng dồn lỗi hoặc sửa expected sau khi thấy observed. Nếu một lỗi có nhiều nguyên nhân có thể xảy ra, hồ sơ ghi hiện tượng và cửa còn thiếu thay vì gán ngay cho một thành phần.

## 6. Oracle cục bộ: tách cửa điều kiện và cửa số liệu

### 6.1. Cách dùng và giới hạn

Chương trình sau tự chứa. Có thể đọc hoặc chạy trong JavaScript hiện đại trên máy được phép; nó chỉ tạo mảng, so chuỗi và tính BigInt từ fixture. Không gọi endpoint hoặc thực hiện validation SAP. Từ `PASS` được in ra chỉ xác nhận các phép tính/ca học tập trong mã.

`readiness` chỉ kiểm tính nhất quán của phiếu tổng hợp mà người học đã nhận. Nó không khám phá mạng hay xác thực chữ ký của phiếu; ngoài bài học, nguồn và thẩm quyền của bằng chứng phải được kiểm riêng. `compare` không tự lọc observed theo persona, vì làm vậy có thể giấu dòng ngoài quyền đã lọt vào output.

```javascript
// NET-02: synthetic-only, no network or file access.
const raw = [
  ['L01','100','A100',2026,'011','POSTED','D100','10','USD','1000.00','650.00'],
  ['L02','100','A100',2026,'011','POSTED','D100','20','USD','250.00','150.00'],
  ['L03','100','A100',2026,'011','POSTED','D101','10','USD','-100.00','-60.00'],
  ['L04','100','A100',2026,'011','POSTED','D102','10','USD','0.00','0.00'],
  ['L05','100','A100',2026,'011','POSTED','D103','10','EUR','300.00','210.00'],
  ['L06','100','A100',2026,'011','POSTED','D104','10','EUR','80.00','50.00'],
  ['L07','100','B200',2026,'011','POSTED','D100','10','USD','700.00','420.00'],
  ['L08','100','B200',2026,'011','POSTED','D105','10','USD','-50.00','-30.00'],
  ['L09','100','B200',2026,'011','POSTED','D106','10','EUR','120.00','72.00'],
  ['L10','100','C300',2026,'011','POSTED','D107','10','USD','900.00','540.00'],
  ['L11','100','A100',2026,'011','DRAFT','D108','10','USD','400.00','240.00'],
  ['L12','100','A100',2025,'011','POSTED','D109','10','USD','200.00','120.00'],
  ['L13','100','A100',2026,'012','POSTED','D110','10','USD','50.00','30.00'],
  ['L14','200','A100',2026,'011','POSTED','D111','10','USD','600.00','360.00']
];
const fields = ['ID','CLIENT','COMPANY','FY','PERIOD','STATE',
                'DOCUMENT','ITEM','CURRENCY','NET','COST'];
const source = raw.map(v => ({SOURCE:'SRC_QA',LEDGER:'0L',SNAPSHOT:'S1',
  ...Object.fromEntries(fields.map((f,i) => [f,v[i]]))}));
const copy = rows => rows.map(r => ({...r}));
const eq = (v,w,label) => {
  if (v !== w) throw new Error(label + ': unexpected result');
};
const cents = value => {
  if (typeof value !== 'string' || !/^-?\d+\.\d{2}$/.test(value))
    throw new Error('MISSING_OR_INVALID_AMOUNT');
  const negative = value.startsWith('-');
  const unsigned = negative ? value.slice(1) : value;
  const [a,b] = unsigned.split('.');
  return (negative ? -1n : 1n) * (BigInt(a)*100n + BigInt(b));
};
const keyFields = ['SOURCE','CLIENT','LEDGER','COMPANY','FY','DOCUMENT','ITEM'];
const key = r => JSON.stringify(keyFields.map(f => r[f]));
const doc = r => JSON.stringify(keyFields.slice(0,-1).map(f => r[f]));
const policy = {U_A:['A100'], U_AB:['A100','B200']};
const scope = persona => {
  if (!policy[persona]) throw new Error('UNKNOWN_PERSONA');
  return source.filter(r => r.CLIENT==='100' && r.FY===2026 &&
    r.PERIOD==='011' && r.STATE==='POSTED' && policy[persona].includes(r.COMPANY));
};
const checkRows = rows => {
  const seen = new Set();
  for (const r of rows) {
    if (keyFields.some(f => r[f]===null || r[f]===undefined || r[f]===''))
      throw new Error('MISSING_KEY');
    if (!['USD','EUR'].includes(r.CURRENCY)) throw new Error('INVALID_CURRENCY');
    cents(r.NET); cents(r.COST);
    if (seen.has(key(r))) throw new Error('DUPLICATE_KEY');
    seen.add(key(r));
  }
};
const controls = rows => {
  checkRows(rows);
  const groups = {};
  for (const r of rows) {
    const g = groups[r.CURRENCY] ??= {rows:0,docs:new Set(),net:0n,cost:0n};
    g.rows++; g.docs.add(doc(r)); g.net+=cents(r.NET); g.cost+=cents(r.COST);
  }
  return {rows:rows.length,docs:new Set(rows.map(doc)).size,
    groups:Object.fromEntries(Object.entries(groups).map(([c,g]) =>
      [c,{rows:g.rows,docs:g.docs.size,net:g.net,cost:g.cost,margin:g.net-g.cost}]))};
};
const compare = (expected, observed) => {
  checkRows(expected); checkRows(observed);
  const e = new Map(expected.map(r => [key(r),r]));
  const o = new Map(observed.map(r => [key(r),r]));
  const missing = [...e.keys()].filter(k => !o.has(k));
  const extra = [...o.keys()].filter(k => !e.has(k));
  const attributeErrors = [], valueErrors = [], delta = {};
  for (const [k,a] of e) {
    const b = o.get(k); if (!b) continue;
    const attrs = ['CURRENCY','PERIOD','STATE','SNAPSHOT'];
    if (attrs.some(f => a[f] !== b[f])) { attributeErrors.push(a.ID); continue; }
    const n = cents(b.NET)-cents(a.NET), c = cents(b.COST)-cents(a.COST);
    if (n!==0n || c!==0n) valueErrors.push(a.ID);
    const d = delta[a.CURRENCY] ??= {net:0n,absNet:0n,cost:0n,absCost:0n};
    d.net+=n; d.absNet+=n<0n ? -n : n;
    d.cost+=c; d.absCost+=c<0n ? -c : c;
  }
  return {missing,extra,attributeErrors,valueErrors,delta,
    pass:missing.length+extra.length+attributeErrors.length+valueErrors.length===0};
};
const manifest = {
  route:'R_CC', feature:'RF_INITIAL', tenant:'DSP_QA',
  account:'ACCREF_DSP_QA', location:'LOC_QA_01',
  mapping:'MAP_SRC_QA_RFA', endpoint:'ENDPOINTREF_RFA',
  identity:'IDREF_A', supportConfirmed:true, networkAttested:true,
  resourceAttested:true, trustAttested:true,
  evidenceUntil:'2026-12-17T11:00:00+07:00'
};
const readiness = (m,now) => {
  const required = ['supportConfirmed','networkAttested','resourceAttested','trustAttested'];
  const match = m.route==='R_CC' && m.feature==='RF_INITIAL' && m.tenant==='DSP_QA'
    && m.account==='ACCREF_DSP_QA' && m.location==='LOC_QA_01'
    && m.mapping==='MAP_SRC_QA_RFA' && m.endpoint==='ENDPOINTREF_RFA'
    && m.identity==='IDREF_A';
  return match && required.every(f => m[f]===true)
    && Date.parse(now)<=Date.parse(m.evidenceUntil);
};
const a = scope('U_A'), ab = scope('U_AB');
const ca = controls(a), cab = controls(ab);
eq(ca.rows,6,'A rows'); eq(ca.docs,5,'A docs');
eq(ca.groups.USD.net,115000n,'A USD'); eq(ca.groups.USD.cost,74000n,'A cost');
eq(ca.groups.EUR.net,38000n,'A EUR'); eq(ca.groups.EUR.cost,26000n,'A EUR cost');
eq(cab.rows,9,'AB rows'); eq(cab.docs,8,'AB docs');
eq(cab.groups.USD.net,180000n,'AB USD'); eq(cab.groups.USD.cost,113000n,'AB cost');
eq(cab.groups.EUR.net,50000n,'AB EUR'); eq(cab.groups.EUR.cost,33200n,'AB EUR cost');
eq(compare(a,copy(a)).pass,true,'baseline');
const lostZero = a.filter(r => r.ID!=='L04');
eq(controls(lostZero).groups.USD.net,115000n,'zero has no net effect');
eq(compare(a,lostZero).pass,false,'missing zero');
const compensated = copy(a);
compensated.find(r => r.ID==='L01').NET='1010.00';
compensated.find(r => r.ID==='L02').NET='240.00';
const d = compare(a,compensated);
eq(d.delta.USD.net,0n,'signed compensation');
eq(d.delta.USD.absNet,2000n,'absolute compensation'); eq(d.pass,false,'reject compensation');
eq(compare(a,[...copy(a),{...source.find(r => r.ID==='L10')}]).pass,false,'outside scope');
const currencyWrong = copy(a); currencyWrong.find(r=>r.ID==='L05').CURRENCY='USD';
eq(compare(a,currencyWrong).pass,false,'currency');
const stale = copy(a); stale.find(r=>r.ID==='L02').NET='240.00';
eq(compare(a,stale).pass,false,'stale value');
const nullAmount = copy(a); nullAmount[0].NET=null;
let invalidCaught=false;
try { compare(a,nullAmount); } catch(e) { invalidCaught=e.message==='MISSING_OR_INVALID_AMOUNT'; }
eq(invalidCaught,true,'NULL gate');
let duplicateCaught=false;
try { compare(a,[...copy(a),{...a[0]}]); } catch(e) { duplicateCaught=e.message==='DUPLICATE_KEY'; }
eq(duplicateCaught,true,'duplicate gate');
eq(readiness(manifest,'2026-12-17T09:30:00+07:00'),true,'paper readiness');
eq(readiness({...manifest,location:'LOC_QA_02'},'2026-12-17T09:30:00+07:00'),false,'location');
eq(readiness({...manifest,trustAttested:false},'2026-12-17T09:30:00+07:00'),false,'trust');
eq(readiness(manifest,'2026-12-17T11:01:00+07:00'),false,'evidence expired');
const ageMinutes = (Date.parse('2026-12-17T09:30:00+07:00')
  - Date.parse('2026-12-17T09:00:00+07:00'))/60000;
eq(ageMinutes,30,'source age');
console.log('NET-02 synthetic arithmetic and supplied-manifest checks PASS; SAP runtime NOT RUN');
```

### 6.2. Vì sao oracle kiểm theo thứ tự này?

**Kiểm khóa/NULL trước:** một join đối chiếu trên khóa trùng có thể nhân chính dữ liệu kiểm thử. Chương trình từ chối duplicate thay vì cộng trùng rồi kết luận hai tổng giống nhau. Amount thiếu cũng là cổng dừng; không thay bằng 0.

**Giữ observed nguyên vẹn:** expected được chốt theo persona, nhưng observed không được tự lọc lại. Nếu L10/C300 xuất hiện, `extra` phải thể hiện lỗi. Lọc C300 trước phép so sẽ che chính vấn đề cần kiểm.

**So thuộc tính trước delta:** currency khác thì không có phép trừ tiền cùng đơn vị hợp lệ. Chương trình ghi lỗi thuộc tính thay vì đổi currency để tính một delta đẹp. Một dòng chuyển nhầm kỳ của cùng khóa cũng phải bị ghi nhận.

**Không dùng tổng delta làm phán quyết:** hai số lệch trái dấu có thể triệt tiêu. `pass` phụ thuộc từng khóa và trường, không phụ thuộc `delta.net===0`. Delta chỉ giúp giải thích sai khác ở các cặp dòng đủ điều kiện so.

Oracle không kiểm mọi biến thể của một source connector. Nó chưa chứng minh phân trang thật, retry thật, tính toàn vẹn đường truyền, delta token, mapping của CDS hoặc việc nguồn khóa cùng snapshot. Những phần đó phải có ca runtime và bằng chứng phù hợp riêng khi được giao.

## 7. Đọc trạng thái validation và khoanh vùng lỗi

### 7.1. Không đồng nhất bốn loại “đạt”

| Nhãn trong hồ sơ | Nghĩa chính xác | Không có nghĩa |
|---|---|---|
| `DOCUMENTED` | Tài liệu nguồn và tổ hợp feature đã được đối chiếu | Một hệ thống thật đã đáp ứng prerequisite |
| `PAPER_READY` | Các phiếu giả lập khớp route và còn hiệu lực | Tunnel/agent thật đang hoạt động |
| `FIXTURE_PASS` | Tập hằng số qua phép so khóa/giá trị | Lượt đọc nguồn hoặc replication runtime đã chạy |
| `RUNTIME_VERIFIED` | Có kết quả thật của lượt đã được cho phép và đủ bằng chứng | Toàn bộ người dùng, object, feature và thời điểm sau đều được bảo đảm |

Bài chỉ cung cấp ba lớp đầu. Không điền lớp cuối dựa vào thông báo do oracle in ra. Một validation thành công ở feature A cũng chưa thay lần đọc object, thử delta hoặc kiểm quyền của feature B.

### 7.2. Nhật ký quan sát giả lập NET-02

Mỗi hàng là một ca riêng, bắt đầu từ hợp đồng ban đầu. Các thông báo dưới đây là nhãn diễn giải học tập, không phải trích nguyên văn thông báo lỗi SAP.

| Ca | Quan sát giả lập | Cổng phải giữ | Kết luận và đầu mối |
|---|---|---|---|
| N01 | Connector Connected, connection chọn LOC_QA_02 | Location không khớp phiếu | Chưa đủ route; quản trị connector xác nhận |
| N02 | Location đúng, trust chưa có xác nhận endpoint RFA | Chưa xác minh trust | Dừng lượt; chủ PKI xử lý, không bỏ kiểm certificate |
| N03 | DP Agent Connected, chưa có phiếu agent–nguồn | Thiếu một đoạn của route B | Chưa đề nghị test B; không suy từ A |
| N04 | Validation giả lập của R_CC thành công, output U_A có L10 | Cửa phạm vi không đạt | Dừng đọc thêm; chủ truy cập/chủ dữ liệu rà identity |
| N05 | Output U_A thiếu L04 nhưng USD/EUR đúng | Cửa độ phủ không đạt | Giữ khóa thiếu; chưa quy do mạng |
| N06 | Output U_A L01 +10, L02 −10 | Cửa giá trị không đạt | Net khớp, abs delta 20 USD; chủ pipeline điều tra |
| N07 | U_A có đúng S1 và bộ số chuẩn | Fixture phù hợp | Chưa có runtime thật; giữ giới hạn bằng chứng |
| N08 | Quan sát 11:01 nhưng phiếu hết hạn 11:00 | Cửa thời hiệu bằng chứng | Xác nhận lại trước lượt mới, không dùng giấy cũ |
| N09 | Agent/connector đúng nhưng object phiên bản khác | Cửa object/contract không đạt | Không so chung expected V1, chủ nguồn làm rõ |
| N10 | Lượt mới timeout, bảng cũ S1 vẫn hiển thị | Chưa có kết quả mới được chấp nhận | Giữ lịch sử và mốc nguồn cũ, không đổi nhãn thành mới |

Những từ “trust”, “route” hoặc “identity” là lớp cần kiểm, chưa phải nguyên nhân gốc đã chứng minh. Một timeout không đủ để kết luận firewall. Một bảng rỗng không đủ để kết luận không có chứng từ. Một lỗi quyền không được xử lý bằng cách thử object khác ngoài phạm vi.

### 7.3. Cây quyết định ngắn trước khi nhờ sửa cấu hình

1. **Đúng hợp đồng không?** So tenant, source, feature, mode, object/version và persona. Nếu khác, dừng phép so, không sửa số liệu.
2. **Đủ phiếu thành phần không?** Với route đang xét, chỉ yêu cầu thành phần thực sự cần theo tài liệu. Nếu chưa rõ, ghi UNKNOWN.
3. **Đúng đoạn và còn hiệu lực không?** Kiểm reference của route, trust, identity và thời gian. Không dùng bằng chứng máy khác hoặc tenant khác.
4. **Có lượt được phép và kết quả hoàn chỉnh không?** Không có output mới thì chưa lấy bảng cũ làm observed mới.
5. **Output đúng khóa và thuộc tính không?** Kiểm hai chiều, duplicate/NULL và amount có currency; ghi đúng cửa thất bại.
6. **Kết luận có vượt bằng chứng không?** Một mẫu đúng chỉ hỗ trợ phạm vi đã thử; high load, delta và failover chưa thử vẫn để riêng.

Trình tự này tiết kiệm công việc cho đội mạng. Một trường hợp bỏ `STATE=POSTED` cần bằng chứng phép chọn dữ liệu trước khi mở yêu cầu thay firewall. Ngược lại, chưa có dữ liệu hoàn chỉnh do một đoạn route chưa xác nhận thì chưa có căn cứ đổ lỗi cho công thức NET.

## 8. Sản phẩm mẫu: hồ sơ sẵn sàng kết nối NET-02 đã điền

### 8.1. Bộ hiện vật có thể bàn giao

Gói học tập gồm contract R_CC, hai phiếu thành phần CC/PKI, danh sách cửa còn mở, fixture S1, expected riêng U_A/U_AB, oracle và ma trận ca. Không kèm endpoint thật, secret, log thô hoặc dữ liệu SAP thực.

```text
CASE_ID: NET-02
ENVIRONMENT: DSP_QA / FIN_IN
SOURCE_REFERENCE: SRC_QA / object LAB_DOC_V1 / contract V1
PRIMARY_ROUTE: R_CC / RF_INITIAL
COMPARISON_ROUTE: R_DP / remote tables SDI, chưa đủ phiếu nguồn
TENANT_ACCOUNT_REFERENCE: ACCREF_DSP_QA
LOCATION_REFERENCE: LOC_QA_01
MAPPING_REFERENCE: MAP_SRC_QA_RFA
ENDPOINT_REFERENCE: ENDPOINTREF_RFA
IDENTITY_REFERENCES: IDREF_A và IDREF_AB, tách lượt
EVIDENCE_WINDOW: tới 11:00 ngày 17/12/2026 UTC+7
DATA_REFERENCE: S1, SOURCE_AS_OF 09:00 cùng ngày
OBSERVATION_TIME_FOR_FIXTURE: 09:30 UTC+7
U_A_EXPECTED: L01-L06; 6 dòng/5 chứng từ; USD 1150/740; EUR 380/260
U_AB_EXPECTED: L01-L09; 9 dòng/8 chứng từ; USD 1800/1130; EUR 500/332
PAPER_READINESS: phù hợp R_CC khi đủ xác nhận và còn thời hiệu
FIXTURE_ARITHMETIC: phù hợp bảng kiểm soát
SAP_RUNTIME: chưa thực hiện
OPEN_ITEMS: xác nhận prerequisite nguồn thực và identity thực; kiểm runtime riêng
DECISION: chỉ sẵn sàng về hồ sơ học tập; chưa nghiệm thu kết nối vận hành
```

Sản phẩm đầu-cuối là **hồ sơ NET-02 ở trên cùng bộ số kỳ vọng mục 5 và oracle mục 6**, không phải một connection đã được tạo. Người nhận dùng phiếu để kiểm cửa source–feature/thành phần, dùng S1 để tái tính hai persona rồi ghi kết luận theo từng lớp DOCUMENTED, PAPER_READY, FIXTURE_PASS và runtime. Trong gói hiện tại, chỉ các kiểm tra hồ sơ và tính toán tổng hợp có kết quả; cửa xác nhận hệ thống thật vẫn mở, nên không bàn giao nhãn RUNTIME_VERIFIED.

### 8.2. Các quyết định thiết kế cần giải thích được

1. **Gắn mọi bằng chứng vào một route/feature.** Điều này ngăn lấy connector của A chứng minh remote tables của B hoặc lấy validation metadata chứng minh data flow. Khi đổi feature, lập danh sách delta prerequisite chứ không thay nhãn hồ sơ cũ.
2. **Dùng endpoint và identity reference thay giá trị bí mật.** Người rà soát vẫn đối chiếu được scope và người chịu trách nhiệm mà không mang credential hoặc chi tiết mạng không cần thiết vào tài liệu bài học.
3. **Tách readiness kỹ thuật khỏi cửa dữ liệu.** N05/N06 cho thấy một đường có vẻ hoạt động vẫn có thể thiếu khóa hoặc sai tiền. U_A/U_AB và currency được so riêng để không che lỗi phạm vi.
4. **Giữ trường chưa thực hiện ngay cạnh quyết định.** Không nói “đã kết nối thành công, chỉ chờ test thật”. Kết luận hiện tại là hồ sơ tổng hợp phù hợp để học kiểm thử; runtime còn chưa thực hiện.

### 8.3. Điều kiện nghiệm thu của từng phần

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và cách kết luận (Then) |
|---|---|---|
| Phiếu R_CC khớp DSP_QA/LOC_QA_01/RFA và còn hiệu lực | So đầy đủ reference và cửa support/network/resource/trust | Chỉ ghi PAPER_READY; không tạo RUNTIME_VERIFIED |
| Fixture S1, U_A, cùng V1 và kỳ 011 | So khóa/thuộc tính/amount rồi tính nhóm | Đúng L01–L06, 6/5; USD 1150/740 và EUR 380/260; mỗi khóa một lần |
| Fixture S1, U_AB, cùng V1 | Chạy phép so riêng, xác nhận vùng chung và phần B200 | Đúng 9/8; thêm đúng L07–L09, không có C300 hoặc client 200 |
| Ca độc lập mất L04, bù trừ hoặc khác currency | Giữ observed nguyên vẹn và kiểm trước tổng | Từ chối ở đúng cửa, ghi lỗi cụ thể; không quy nguyên nhân mạng khi chưa có chứng cứ |

**Ngoại lệ route B:** chưa có phiếu agent–nguồn, nên chưa thể nói B sẵn sàng. Không cài thêm DP Agent vào A để làm danh sách thành phần “đầy đủ hơn”. Thành phần thừa cũng tạo trách nhiệm vận hành và truy cập, không phải mặc nhiên tăng độ tin cậy.

**Ngoại lệ identity:** nếu chưa xác nhận danh tính nguồn thực, dù observed khớp bảng tiền, hồ sơ vẫn thiếu cửa danh tính. Không giảm yêu cầu này thành một việc hành chính sau nghiệm thu.

**Ngoại lệ thời gian:** khi phiếu hết hạn hoặc nguồn thay certificate/mapping, phải xác nhận tác động và điều kiện thử lại. Không giả định một trạng thái xanh có hiệu lực vô hạn.

## 9. Bộ ca kiểm tra trước bàn giao

| ID | Thay đổi độc lập | Kỳ vọng kiểm chứng |
|---|---|---|
| T01 | R_CC/PAPER_READY theo phiếu hợp lệ | Đạt tính nhất quán hồ sơ, runtime chưa chạy |
| T02 | Đổi tenant thành DSP_PROD | Không dùng bằng chứng QA để chấp nhận |
| T03 | Location đổi LOC_QA_02 | Không khớp route, chưa đề nghị lượt đọc |
| T04 | Trust reference khác endpoint | Chưa đủ trust đúng đường, không bỏ validation |
| T05 | R_DP thiếu xác nhận tới nguồn | UNKNOWN cho B, không suy từ agent Connected |
| T06 | U_A bản gốc | 6 dòng/5 chứng từ; hai nhóm tiền đúng |
| T07 | U_AB bản gốc | 9 dòng/8 chứng từ; vùng A100 khớp U_A |
| T08 | U_A thiếu dòng 0 L04 | FAIL thiếu khóa dù tổng không đổi |
| T09 | NET L01 +10, L02 −10 | FAIL hai khóa; net delta 0, abs delta 20 USD |
| T10 | Thêm L10/C300 | FAIL thừa scope; không lọc lại observed để che |
| T11 | L05 đổi EUR thành USD | FAIL thuộc tính, không tính một tổng tiền hỗn hợp |
| T12 | L01 thiếu NET | Dừng cổng dữ liệu thiếu, không COALESCE 0 |
| T13 | Lặp L01 | Dừng cổng khóa trùng trước đối chiếu |
| T14 | Dùng source period 012 | Không cùng phạm vi, không so với oracle kỳ 011 |
| T15 | Phiếu hết hạn 11:00, xem lúc 11:01 | Chưa đủ bằng chứng hiện hành |
| T16 | Lượt mới lỗi, số cũ còn hiện | Giữ mốc accepted trước, runtime mới chưa đạt |

Chương trình kiểm trực tiếp T01/T03/T04/T06–T13/T15 và tuổi nguồn bằng dữ liệu tổng hợp tương ứng; các ca còn lại là yêu cầu đọc hồ sơ, không phải các phép mạng được chương trình thực thi. Không gắn nhãn “16 ca runtime PASS” cho ma trận này.

## Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân và hệ quả | Cách sửa ở đúng phạm vi |
|---|---|---|
| Mọi nguồn đều thêm Cloud Connector và DP Agent | Bỏ qua feature/provisioning option; tăng thành phần nhưng vẫn có thể sai route | Chốt source–feature, tra prerequisite và chỉ giữ thành phần được yêu cầu |
| Dùng Connected của connector thay readiness toàn bộ | Chỉ có bằng chứng một đoạn hoặc một account; route tới object vẫn có thể thiếu resource/trust | So tenant/location/mapping/resource và các cửa còn thiếu |
| DP Agent có trong danh sách nên coi nguồn sẵn sàng | Trạng thái agent–tenant không chứng minh đoạn tới nguồn; thiếu adapter hoặc quyền nguồn vẫn có thể chặn đọc object | Yêu cầu phiếu đúng hai đoạn và adapter đúng route |
| Nhầm account BTP với account cho tenant Datasphere | Mapping trỏ nhầm ngữ cảnh, khiến phiếu của account khác bị dùng để chấp nhận route dự kiến | Dùng account reference được xác nhận từ đúng tenant |
| Chứng minh mạng bằng laptop mở được trang | Máy quan sát khác nơi thực thi | Ghi bên quan sát và lấy xác nhận từ thành phần của route được duyệt |
| Thêm IP riêng hoặc mở dải rộng để thử | Nhầm phía nhận và public client/proxy; tăng phạm vi không cần thiết | Chuyển chủ mạng xác nhận đúng phía, không tự sửa allowlist |
| Bỏ kiểm certificate khi validation lỗi | Thay điều kiện an toàn, chưa sửa trust đúng endpoint | Dừng lượt, chuyển PKI với reference và lỗi tối thiểu |
| Ghi password/token vào biên bản để dễ tái lập | Secret đi theo tài liệu và audience không phù hợp | Chỉ ghi credential reference cùng chủ quản lý, dùng cơ chế đã duyệt |
| Tổng đúng nên bỏ dòng 0 | Mất L04 mà NET không đổi | Kiểm tập khóa hai chiều và số chứng từ trước tổng tiền |
| Trộn persona hoặc lọc observed sau lấy | Dòng ngoài quyền bị che khỏi bằng chứng | Lập lượt riêng và giữ output nguyên vẹn trong phạm vi được phép |
| Mọi timeout đều quy firewall | Chưa tách route, source processing, giới hạn hoặc dữ liệu cũ | Ghi lớp bằng chứng, thời điểm, phần chưa biết và chủ xử lý |
| Validation A thành công nên nghiệm thu B | Feature/identity/object khác chưa thử | Giữ kết luận theo đúng route/RUN_ID và thu ca B riêng |

## Bài thực hành

### Bài 1 — Chọn đúng checklist

Một yêu cầu sử dụng replication flow từ nguồn on-premise trong thiết kế A. Người khác đưa ảnh DP Agent Connected của thiết kế B và đề nghị ghi “hạ tầng đạt”. Hãy viết ba thông tin phải đối chiếu và một kết luận không vượt bằng chứng. Không đề xuất cài hoặc thay cấu hình thật.

### Bài 2 — Đọc phiếu location

CC-E01 xác nhận DSP_QA/LOC_QA_01/MAP_SRC_QA_RFA, còn hiệu lực tới 11:00. Connection ghi LOC_QA_02. Lúc 09:30 có được tiếp tục đối chiếu runtime của R_CC như cùng một route không? Nêu thông tin tối thiểu cần chuyển cho chủ connector, không kèm endpoint hoặc credential thật.

### Bài 3 — Tính bộ số và khóa chứng từ

Từ bảng 14 dòng, xác định tập dòng U_A/U_AB, số chứng từ và bốn nhóm tiền. Vì sao D100 của B200 không trùng D100 của A100? Nếu không có dữ liệu runtime, các phép tính này chứng minh điều gì và chưa chứng minh điều gì?

### Bài 4 — Hai tổng khớp nhưng hai lỗi khác nhau

Ca A mất L04. Ca B giữ đủ dòng, NET L01 đổi thành 1010.00 và L02 thành 240.00. Mỗi ca độc lập. Hãy tính số dòng/chứng từ hoặc signed/abs delta phù hợp; viết quyết định nghiệm thu và một giả thuyết cần bằng chứng thêm thay vì đổ ngay cho mạng.

### Bài 5 — Trust và danh tính

PKI-E01 xác nhận endpoint của route B, nhưng bạn đang rà route A. Đồng thời có file U_A được xuất bằng identity U_AB rồi lọc A100. Hai bằng chứng có đủ xác nhận route A/U_A không? Giải thích hai cửa độc lập và cách xử lý trong phạm vi phiếu, không bỏ bảo vệ hay xin tài khoản rộng hơn.

### Bài 6 — Bàn giao sau một lần thử mới bị lỗi

09:30 đang xem bảng S1 có mốc nguồn 09:00. Một lượt thử mới lúc 10:00 báo timeout, bảng S1 vẫn hiện. Lúc 10:10, người viết biên bản ghi “refresh mới nhất thành công, tuổi nguồn 10 phút”. Hãy sửa câu kết luận, tính tuổi nguồn theo dữ kiện hiện có và liệt kê ba mục tối thiểu chuyển cho đầu mối vận hành.

<details>
<summary>Gợi ý đối chiếu Bài 1–6</summary>

**Bài 1:** So source/release/object, feature/mode và provisioning option/tenant của ảnh. Ảnh B chỉ là bằng chứng thành phần của B nếu còn hiệu lực và đúng scope. Với A, chưa có căn cứ từ ảnh đó để xác nhận connector, route nguồn hoặc runtime. Kết luận: “Chưa đủ bằng chứng hạ tầng A; cần phiếu đúng R_CC và các cửa support/route/trust/identity theo kế hoạch.”

**Bài 2:** Không. LOC_QA_02 khác LOC_QA_01 nên chưa là cùng đường đã được duyệt, dù trạng thái chung của connector xanh. Chuyển CASE_ID, tenant reference, route/feature, location dự kiến và quan sát, mã CC-E01, giờ quan sát 09:30 cùng múi giờ. Chủ connector xác nhận mapping/location; không thử các location lần lượt để chọn cái chạy được.

**Bài 3:** U_A = L01–L06, 6 dòng/5 chứng từ; USD NET/COST 1150/740, EUR 380/260. U_AB = L01–L09, 9/8; USD 1800/1130, EUR 500/332. Khóa chứng từ có COMPANY và các thành phần nguồn/client/ledger/năm, nên D100/B200 là chứng từ riêng. Đây là kiểm số fixture và expected độc lập; chưa chứng minh mạng, identity, extraction hoặc runtime SAP.

**Bài 4:** Ca A còn 5 dòng/4 chứng từ, tiền giữ nguyên; FAIL độ phủ. Ca B vẫn 6/5, delta USD +10/−10, signed 0 và abs 20 USD; FAIL giá trị từng khóa. Ca A có thể do filter hay giới hạn output; ca B có thể do mapping/biến đổi. Đó là giả thuyết, cần log/bằng chứng của đúng tầng do người có quyền cung cấp, không kết luận firewall hoặc nguồn sai từ hai tổng.

**Bài 5:** Không đủ. Trust của B không chứng minh endpoint A, còn file lấy bằng U_AB không phải bằng chứng effective identity U_A dù lọc ra cùng tiền. Giữ hai ngoại lệ trust/identity tách biệt; nhờ đúng chủ PKI và chủ truy cập xác nhận reference, chuẩn bị lượt U_A riêng khi được duyệt. Không bỏ validation hoặc dùng tài khoản rộng hơn để ép kết quả.

**Bài 6:** “Lượt thử 10:00 bị timeout; chưa có kết quả mới được chấp nhận. Bảng đang xem vẫn là S1, SOURCE_AS_OF 09:00, tuổi nguồn tại 10:10 là 70 phút.” Không lấy giờ thử làm giờ nguồn. Gửi route/RUN_ID và thời điểm lỗi; mốc nguồn cùng lần accepted trước; lớp/thông báo lỗi tối thiểu không chứa secret và phạm vi cần kiểm. Chưa rõ lượt còn chạy hay đã kết thúc thì không thử chồng vô hạn.

</details>

## Câu hỏi tự kiểm tra

1. Vì sao source name và connection name chưa đủ chọn thành phần mạng?
2. Một DP Agent Connected xác nhận phần nào, và chưa xác nhận phần nào?
3. Tại sao phiếu allowlist phải ghi rõ phía áp dụng và client/proxy reference?
4. TLS Server trust khác quyền đọc object và chính sách dòng thế nào?
5. Vì sao expected được lọc theo persona nhưng observed không được tự lọc lại trước đối chiếu?
6. Validation thành công và tổng tiền đúng có đủ chấp nhận việc mất L04 không?
7. Một phiếu readiness trên giấy hết hạn có thể được giữ làm bằng chứng hiện hành chỉ vì chưa ai báo thay đổi không?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Feature, mode, release, provisioning option và object quyết định prerequisite; tên hiển thị không chứa đầy đủ hợp đồng đó.
2. Nếu đúng tenant và còn hiệu lực, nó hỗ trợ một phần trạng thái agent–tenant. Chưa chứng minh adapter/object/quyền nguồn, đường agent–nguồn hay output dữ liệu đã đúng.
3. Vì phía nguồn và phía Datasphere kiểm khác hướng; public client/proxy có thể khác địa chỉ nội bộ. Thiếu scope sẽ không biết phiếu bảo đảm đoạn nào, và không được tự mở rộng dải để thử.
4. Trust xác nhận quan hệ tin cậy server ở đường phù hợp; quyền object cho phép thao tác với đối tượng; chính sách dòng giới hạn tập dữ liệu. Một cửa đạt không thay hai cửa còn lại.
5. Expected là chính sách độc lập; lọc observed lại sẽ xóa bằng chứng dòng thừa hoặc sai kỳ đã lọt vào kết quả. So nguyên output đã thu trong kế hoạch, không đọc thêm dữ liệu thật ngoài phạm vi.
6. Không. L04 có giá trị 0 nên thiếu nó không đổi tổng, nhưng giảm độ phủ và số chứng từ. Giữ FAIL khóa thiếu, chưa quy nguyên nhân cho mạng.
7. Không. Hết thời hiệu là cửa thiếu bằng chứng, không phải chứng minh hạ tầng đã hỏng. Cần xác nhận lại theo quy trình rồi mới dùng cho lượt mới.

</details>

## Checklist nghiệm thu hồ sơ sẵn sàng kết nối

- [ ] Tenant, space, source/release, object/interface/version, feature và mode đã được chốt.
- [ ] Cloud Connector/DP Agent/provisioning option được chọn từ tài liệu đúng tổ hợp, không từ ảnh connection khác.
- [ ] Account/location/mapping hoặc agent/adapter khớp đúng route và còn hiệu lực.
- [ ] Bằng chứng mỗi đoạn ghi nơi quan sát, phía áp dụng, chủ xác nhận và endpoint reference.
- [ ] Trust, effective identity, quyền object và chính sách dòng có cửa riêng; hồ sơ không chứa secret.
- [ ] Chưa có thông tin thì ghi UNKNOWN, không tự dò mạng, bỏ validation hoặc đổi allowlist.
- [ ] U_A/U_AB có expected độc lập, snapshot S1 và bộ lọc kỳ/trạng thái/client thống nhất.
- [ ] Khóa dòng/chứng từ đầy đủ, duplicate/NULL được chặn trước so amount.
- [ ] Dòng 0 L04, số âm và các currency được giữ; không chỉ so tổng ròng.
- [ ] So khóa hai chiều, thuộc tính và số tiền theo từng khóa; observed không bị lọc lại để che scope thừa.
- [ ] Tài liệu, phiếu giả lập, phép tính fixture và runtime chưa thực hiện được tách rõ.
- [ ] Bàn giao giới hạn kết luận, ngoại lệ, điều kiện thử lại và đầu mối vận hành của đúng route.

## 10. Tổng kết

Một hồ sơ mạng tốt không phải danh sách phần mềm đã cài, mà là chuỗi bằng chứng cho đúng đường lấy dữ liệu. Chọn thành phần từ source–feature; nối tenant/account/location hoặc agent/adapter với đúng endpoint và danh tính; sau đó kiểm output bằng khóa, currency và mốc nguồn.

Trong NET-02, giấy tờ của R_CC có thể nhất quán và fixture có thể cho đúng USD/EUR nhưng runtime SAP vẫn chưa được thực hiện. Giữ ranh giới đó giúp người đọc biết chính xác còn thiếu gì trước khi xây mô hình, thay vì kế thừa một dòng “connection OK” không thể kiểm lại.

## Tài liệu tham khảo

Nguồn dưới đây là tài liệu SAP chính thức. Một số trang Help được kiểm qua nội dung lập chỉ mục; các bản Markdown SAP-docs được đọc trực tiếp khi có. Fixture NET-02, mã tham chiếu, persona, thời hiệu 11:00, ngưỡng 0 cent và quy trình bằng chứng là thiết kế học tập của bài, không phải cấu hình mặc định hoặc biên bản chứng nhận của SAP. Chọn lại đúng release/feature khi áp dụng.

1. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US): phân loại feature của connection; không đồng nhất validation giữa các feature.
2. [SAP Help — Preparing Connectivity for Connections](https://help.sap.com/docs/SAP_DATASPHERE/9f804b8efa8043539289f42f372c4862/bffbd58c15784a62af0520f171018ded.html): bảng prerequisite và hướng tra theo connection type.
3. [SAP-docs — Preparing Cloud Connector Connectivity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/preparing-cloud-connector-connectivity-35141e7.md): vai trò Cloud Connector theo trường hợp sử dụng; đối chiếu thêm trang connection hiện hành.
4. [SAP-docs — Configure Cloud Connector](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/configure-cloud-connector-f289920.md): subaccount, region/location, mapping và tài nguyên; bài không thực hiện cấu hình.
5. [SAP-docs — Preparing Data Provisioning Agent Connectivity](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/preparing-data-provisioning-agent-connectivity-f1a39d1.md): SDI, agent, tenant, adapter và các prerequisite liên quan.
6. [SAP-docs — Manage IP Allowlist](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/manage-ip-allowlist-a3c2145.md): các danh sách và public client/proxy context; không phải yêu cầu mở địa chỉ trong bài.
7. [SAP-docs — Manage Certificates](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/manage-certificates-46f5467.md): mục đích TLS Server và X.509 Client/Open SQL, trust và thời hạn certificate.
8. [SAP-docs — Prepare Connectivity to SAP S/4HANA On-Premise](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/prepare-connectivity-to-sap-s-4hana-on-premise-8de01dd.md): điều kiện theo remote tables, data flows, replication flows và model import; phân biệt ngữ cảnh legacy với các lựa chọn khác.
9. [SAP-docs — SAP HANA Connections](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Integrating-data-and-managing-spaces/Integrating-Data-Via-Connections/sap-hana-connections-e6b63f1.md): provisioning option và điều kiện khác nhau cho on-premise/cloud, remote tables và flows.
10. [SAP-docs — Prepare Connectivity for Generic OData](https://github.com/SAP-docs/sap-datasphere/blob/main/docs/Administering/Preparing-Connectivity/prepare-connectivity-for-generic-odata-d9c43a2.md): ví dụ cùng connection type nhưng prerequisite khác nhau theo feature; không tự mở dịch vụ nội bộ ra ngoài để đáp ứng điều kiện.
